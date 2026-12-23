"""Cited evidence without sending any user or sensor text to a generator."""

from advisories.enrichment import projection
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


@never_cache
@api_view(["GET"])
def brief(request, pk):
    incident = get_object_or_404(scoped_incidents(request.user), pk=pk)
    rows = scoped_alerts(request.user).filter(
        incident=incident, detection__stream=incident.stream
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
    return Response(
        dict(
            alert=alert.pk,
            incident=incident.pk,
            workspace=incident.stream.agent.workspace_id,
            agent=incident.stream.agent_id,
            mode="evidence_only",
            observed=job.observed,
            confidence=entry.confidence,
            observation=job.rationale,
            reason=why,
            uncertainty=unknown,
            next_step=check,
            runbook="ops-v1/" + kind,
            events=job.event_ids,
            samples=samples,
            enrichment=state,
            advisories=advisories,
            reports=reports,
        )
    )
