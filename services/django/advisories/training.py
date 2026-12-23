"""Prepare analyst-reviewed incident triage examples. Never promote or train here."""

from collections import Counter

from django.db.models import Prefetch
from incidents.models import Activity, Alert, Incident

from .feeds import digest

MAX_INCIDENTS = 2000
STREAMS = {("linux.auth", "auth_failures"), ("linux.network", "identity_change")}


def disposition(incident):
    stream = incident.stream
    if stream.source == "fixture":
        return "fixture"
    if (stream.source, stream.detector) not in STREAMS:
        return "unsupported"
    if incident.status != "resolved":
        return "unresolved"
    alerts = list(incident.alerts.all())
    if not alerts or any(
        item.detection.stream_id != stream.pk
        or item.detection.state != "complete"
        or not item.detection.event_ids
        for item in alerts
    ):
        return "missing_evidence"
    feedback = [
        review
        for review in incident.timeline.all()
        if review.action == "feedback" and review.actor_id
    ]
    if not feedback:
        return "unreviewed"
    if {row.decision for row in feedback} == {"expected"}:
        return "expected"
    if any(row.decision not in ("confirmed", "false_positive") for row in feedback):
        return "uncertain"
    if len({row.decision for row in feedback}) > 1:
        return "conflict"
    if min(row.at for row in feedback) < max(alert.created for alert in alerts):
        return "stale_review"
    return feedback[0].decision


def prepare(workspace):
    incidents = list(
        Incident.objects.filter(stream__agent__workspace_id=workspace)
        .select_related("stream")
        .prefetch_related(
            Prefetch(
                "alerts",
                queryset=Alert.objects.select_related("detection").only(
                    "incident_id",
                    "created",
                    "detection__state",
                    "detection__stream_id",
                    "detection__event_ids",
                    "detection__observed",
                ),
            ),
            Prefetch(
                "timeline",
                queryset=Activity.objects.filter(action="feedback").only(
                    "incident_id", "actor_id", "action", "decision", "at"
                ),
            ),
        )
        .order_by("-bucket", "-id")[: MAX_INCIDENTS + 1]
    )
    counts = Counter()
    examples = []
    groups = {}
    for incident in reversed(incidents[:MAX_INCIDENTS]):
        result = disposition(incident)
        counts[result] += 1
        if result not in ("confirmed", "false_positive"):
            continue
        jobs = [entry.detection for entry in incident.alerts.all()]
        times = [job.observed for job in jobs]
        # Group is split metadata only. Never include a device identifier as a feature.
        group = groups.setdefault(incident.stream.agent_id, len(groups) + 1)
        examples.append(
            dict(
                group=group,
                bucket=incident.bucket.isoformat(),
                source=incident.stream.source,
                features=dict(
                    alert_count=len(jobs),
                    evidence_count=len({key for job in jobs for key in job.event_ids}),
                    span_seconds=(max(times) - min(times)).total_seconds(),
                ),
                label=result,
            )
        )
    meta = dict(
        schema="triage-v1",
        unit="reviewed_incident",
        counts=dict(counts),
        eligible=len(examples),
        groups=len(groups),
        truncated=len(incidents) > MAX_INCIDENTS,
        limit=MAX_INCIDENTS,
    )
    return dict(
        manifest={**meta, "sha256": digest([meta, examples])}, examples=examples
    )
