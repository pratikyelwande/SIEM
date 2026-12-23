"""Unified, workspace-scoped finding projection across scans, rules and logs."""

from accounts.models import Membership
from advisories.enrichment import projection
from agents.views import visible
from django.views.decorators.cache import never_cache
from incidents.views import Page
from network.models import ServiceFinding
from network.reports import safe_service
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import RuleEvidence


class FindingFilter(Page):
    kind = serializers.ChoiceField(
        choices=[
            "unexpected_exposure",
            "vulnerability_match",
            "resource_anomaly",
            "log_anomaly",
            "identity_change",
        ],
        required=False,
    )
    enrichment = serializers.CharField(max_length=32, required=False)


def _kind(detector, advisories):
    if any(a.get("status") == "applicable" for a in advisories):
        return "vulnerability_match"
    if detector == "service_open":
        return "unexpected_exposure"
    if detector in ("cpu_spike", "cpu_sustained", "memory_spike", "memory_sustained"):
        return "resource_anomaly"
    if detector == "identity_change":
        return "identity_change"
    return "log_anomaly"


@never_cache
@api_view(["GET"])
def findings(request):
    """Merge RuleEvidence findings and unlinked ServiceFindings with deduplicated counts."""
    params = FindingFilter(data=request.query_params)
    params.is_valid(raise_exception=True)
    args = params.validated_data
    user = request.user
    agents = visible(user)
    workspaces = set(user.memberships.values_list("workspace_id", flat=True))
    admins = set(
        user.memberships.filter(role=Membership.Role.ADMIN).values_list(
            "workspace_id", flat=True
        )
    )
    grouped = {}

    def merge(key, item):
        existing = grouped.get(key)
        if existing is None:
            grouped[key] = item
            return
        existing["occurrences"] += 1
        if item["last_seen"] > existing["last_seen"]:
            existing["last_seen"] = item["last_seen"]
            existing["summary"] = item["summary"]
            existing["enrichment_status"] = item["enrichment_status"]
            existing["advisory_count"] = item["advisory_count"]
        if item["first_seen"] < existing["first_seen"]:
            existing["first_seen"] = item["first_seen"]
        for ev in item["evidence_ids"]:
            if (
                ev not in existing["evidence_ids"]
                and len(existing["evidence_ids"]) < 16
            ):
                existing["evidence_ids"].append(ev)

    rule_rows = (
        RuleEvidence.objects.filter(job__stream__agent__in=agents)
        .select_related(
            "job__stream__agent",
            "job__alert__incident",
            "finding__after__asset",
        )
        .order_by("-job__observed", "-pk")[:250]
    )
    for entry in rule_rows:
        job = entry.job
        agent = job.stream.agent
        ws = agent.workspace_id
        is_admin = ws in admins
        alert = getattr(job, "alert", None)
        incident = alert.incident if alert else None
        status, advisories = projection(entry)
        detector = job.stream.detector
        kind = _kind(detector, advisories)
        finding_obj = entry.finding
        exposure = finding_obj.after.asset.exposure if finding_obj else "n/a"
        dedup_key = (
            (
                "svc",
                ws,
                str(finding_obj.after.asset_id),
                finding_obj.protocol,
                finding_obj.port,
            )
            if finding_obj
            else (
                "rule",
                ws,
                str(agent.pk),
                detector,
                incident.pk if incident else str(job.pk),
            )
        )
        target = (
            (finding_obj.after.asset.target if is_admin else "masked")
            if finding_obj
            else agent.name
        )
        merge(
            dedup_key,
            dict(
                id=str(job.pk),
                kind=kind,
                exposure_status=exposure,
                summary=job.rationale,
                workspace_id=ws,
                asset=target,
                agent_id=str(agent.pk),
                evidence_ids=[str(e) for e in job.event_ids[:8]],
                why=detector.replace("_", " "),
                severity=incident.severity
                if incident
                else ("medium" if job.score >= job.threshold else "low"),
                confidence=entry.confidence,
                enrichment_status=status,
                advisory_count=len(advisories),
                occurrences=1,
                incident_id=str(incident.pk) if incident else None,
                finding_id=str(finding_obj.pk) if finding_obj else None,
                first_seen=job.observed.isoformat(),
                last_seen=job.observed.isoformat(),
                fixture=job.stream.source == "fixture",
            ),
        )

    unlinked = (
        ServiceFinding.objects.filter(
            after__asset__workspace_id__in=workspaces,
            assessment__isnull=True,
        )
        .select_related("after__asset", "before")
        .order_by("-created", "-pk")[:100]
    )
    for row in unlinked:
        asset = row.after.asset
        ws = asset.workspace_id
        is_admin = ws in admins
        port_info = next(
            (
                p
                for p in row.after.ports
                if p["protocol"] == row.protocol and p["port"] == row.port
            ),
            {},
        )
        svc = safe_service(port_info.get("service"), is_admin) or "unknown service"
        has_ver = bool(port_info.get("product") and port_info.get("version"))
        dedup_key = ("svc", ws, str(asset.pk), row.protocol, row.port)
        merge(
            dedup_key,
            dict(
                id=str(row.pk),
                kind="unexpected_exposure",
                exposure_status=asset.exposure,
                summary=f"Confirmed closed to open {row.protocol.upper()} {svc}"
                + (f" ({row.port})" if is_admin else ""),
                workspace_id=ws,
                asset=asset.target if is_admin else "masked",
                agent_id=str(asset.agent_id) if asset.agent_id else None,
                evidence_ids=[str(row.before_id), str(row.after_id)],
                why=row.rule,
                severity="medium" if asset.exposure == "unexpected" else "low",
                confidence="high",
                enrichment_status="pending" if has_ver else "insufficient_evidence",
                advisory_count=0,
                occurrences=1,
                incident_id=None,
                finding_id=str(row.pk),
                first_seen=row.after.reported.isoformat(),
                last_seen=row.after.reported.isoformat(),
                fixture=asset.fixture,
            ),
        )

    items = list(grouped.values())
    if "kind" in args:
        items = [r for r in items if r["kind"] == args["kind"]]
    if "enrichment" in args:
        items = [r for r in items if r["enrichment_status"] == args["enrichment"]]
    items.sort(key=lambda r: (r["last_seen"], r["id"]), reverse=True)
    start = (args["page"] - 1) * 25
    return Response(dict(count=len(items), results=items[start : start + 25]))
