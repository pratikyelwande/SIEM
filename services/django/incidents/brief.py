"""Cited local RAG retrieval (runbooks + cached advisories + authorized evidence) with evidence-only mode."""

import hashlib
import json
import re
from pathlib import Path

from advisories.enrichment import projection
from advisories.models import Citation
from detection.models import RuleEvidence
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache
from network.reports import evidence
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.response import Response
from telemetry.models import Delivery

from .views import scoped_alerts, scoped_incidents

GUIDE = {
    "resource": (
        "A sustained limit or a deviation can affect service availability.",
        "Compare processes, deployment history and authorized maintenance with the sample times.",
        "Resource usage alone cannot identify a cause or an actor.",
    ),
    "application_signal": (
        "The application recorded a possible injection attempt.",
        "Check authorized application and database audit records for corroborating effects.",
        "Impact, vulnerable software and successful exploitation are unverified.",
    ),
    "service_open": (
        "A previously closed service was reported open.",
        "Compare both report scopes with the approved exposure and the vendor review.",
        "The reports cannot establish exploitation or attribute a change.",
    ),
}
RUNBOOKS_PATH = Path(__file__).resolve().parents[1] / "knowledge" / "ops_runbooks.json"
TOKEN_RE = re.compile(r"[a-z0-9]{2,}")


def retrieve_runbooks(topic, query_text):
    """Retrieve vetted local runbook sections ranked by token overlap (no external calls)."""
    try:
        catalog = json.loads(RUNBOOKS_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    tokens = set(TOKEN_RE.findall(query_text.lower()))
    ranked = []
    for doc in catalog:
        keywords = set(doc.get("keywords", []))
        for idx, section in enumerate(doc.get("sections", []), 1):
            text = section.get("text", "")
            sec_tokens = set(TOKEN_RE.findall(text.lower())) | keywords
            overlap = len(tokens & sec_tokens)
            score = overlap + (5 if doc.get("topic") == topic else 0)
            if score <= 0:
                continue
            digest = hashlib.sha256(
                json.dumps(
                    {"source": doc["source"], "section": idx, "text": text},
                    sort_keys=True,
                ).encode()
            ).hexdigest()[:16]
            ranked.append(
                (
                    score,
                    doc["source"],
                    idx,
                    dict(
                        source=doc["source"],
                        title=doc["title"],
                        section=idx,
                        version=doc["version"],
                        date=doc["date"],
                        digest=digest,
                        excerpt=text,
                        checks=section.get("checks", []),
                    ),
                )
            )
    ranked.sort(key=lambda item: (-item[0], item[1], item[2]))
    return [item[3] for item in ranked[:3]]


def advisory_citations(advisories):
    """Include bounded cached advisory citation metadata without echoing untrusted text."""
    cves = [a["cve"] for a in advisories if a.get("cve")]
    if not cves:
        return []
    status_by_cve = {a["cve"]: a for a in advisories}
    out = []
    for cite in (
        Citation.objects.filter(advisory_id__in=cves)
        .exclude(summary="Withdrawn OSV record.")
        .order_by("advisory_id", "source")[:12]
    ):
        meta = status_by_cve.get(cite.advisory_id, {})
        out.append(
            dict(
                cve=cite.advisory_id,
                source=cite.source,
                reference=cite.reference,
                status=meta.get("status", "unknown"),
                kev=bool(meta.get("kev")),
                checked=cite.checked,
                excerpt="Open Advisories for reviewed catalog citation.",
                untrusted=True,
            )
        )
    return out


@never_cache
@api_view(["GET"])
def brief(request, pk):
    incident = get_object_or_404(scoped_incidents(request.user), pk=pk)
    rows = scoped_alerts(request.user).filter(
        incident=incident,
        detection__stream__agent=incident.stream.agent,
    )
    if "alert" in request.query_params:
        rows = rows.filter(
            pk=serializers.UUIDField().run_validation(request.query_params["alert"])
        )
    alert = rows.order_by("-created").first()
    if not alert:
        return Response({"detail": "Evidence unavailable."}, status=404)
    job = alert.detection
    entry = get_object_or_404(RuleEvidence, job=job)
    try:
        records = job.evidence()
    except Delivery.DoesNotExist:
        return Response({"detail": "Incomplete evidence."}, status=503)
    if not records or any(
        r.document.get("workspace_id") != incident.stream.agent.workspace_id
        or r.document.get("agent_id") != str(incident.stream.agent_id)
        for r in records
    ):
        return Response({"detail": "Evidence unavailable."}, status=503)
    samples = entry.facts.get("samples", [])
    if samples and (
        len(samples) > 91
        or incident.stream.agent.samples.filter(
            sample_id__in=samples, protected=True
        ).count()
        != len(samples)
    ):
        return Response({"detail": "Incomplete measurement evidence."}, status=503)
    reports = None
    if entry.finding_id:
        asset = entry.finding.after.asset
        if (
            asset.agent_id != incident.stream.agent_id
            or asset.workspace_id != incident.stream.agent.workspace_id
            or not evidence(entry.finding, False)
        ):
            return Response({"detail": "Report scope mismatch."}, status=503)
        reports = dict(
            asset=asset.id, after=entry.finding.after_id, before=entry.finding.before_id
        )
    state, advisories = projection(entry)
    kind = job.stream.detector if job.stream.detector in GUIDE else "resource"
    why, check, unknown = GUIDE[kind]
    runbooks = retrieve_runbooks(kind, f"{job.stream.detector} {job.rationale}")
    return Response(
        dict(
            alert=alert.pk,
            incident=incident.pk,
            workspace=incident.stream.agent.workspace_id,
            agent=incident.stream.agent_id,
            detector=job.stream.detector,
            mode="evidence_only",
            rag_mode="local_retrieval_evidence_only",
            observed=job.observed,
            confidence=entry.confidence,
            observation=job.rationale,
            reason=why,
            uncertainty=unknown,
            next_step=check,
            runbook="ops-v1/" + kind,
            runbook_citations=runbooks,
            advisory_citations=advisory_citations(advisories),
            corroborating=entry.facts.get("corroborating", []),
            events=job.event_ids,
            samples=samples,
            enrichment=state,
            advisories=advisories,
            reports=reports,
        )
    )
