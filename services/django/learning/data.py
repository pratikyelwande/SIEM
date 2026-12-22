"""Only reviewed, scoped evidence. No message, operator note, prediction or raw identifier is exported."""

from collections import Counter
from uuid import UUID

from advisories.training import STREAMS, disposition
from django.db.models import Count, OuterRef, Prefetch, Q, Subquery
from django.db.models.functions import Coalesce
from incidents.models import Activity, Alert, Incident
from telemetry.models import Delivery

from ml.triage import MAX_ROWS, Skip, digest, features, fixture, require, validate

from .models import Demo, NormalReview


def incidents(workspace):
    def total(model):
        grouped = (
            model.objects.filter(incident=OuterRef("pk"))
            .values("incident")
            .annotate(n=Count("pk"))
        )
        return Coalesce(Subquery(grouped.values("n")), 0)

    return (
        Incident.objects.filter(stream__agent__workspace_id=workspace)
        .select_related("stream")
        .annotate(n=total(Alert), reviews=total(Activity))
        .filter(n__lte=32, reviews__lte=128)
        .prefetch_related(
            Prefetch(
                "alerts",
                queryset=Alert.objects.select_related("detection").order_by(
                    "detection__observed", "pk"
                ),
            ),
            Prefetch(
                "timeline",
                queryset=Activity.objects.filter(action="feedback")
                .only("actor_id", "decision", "incident_id", "at", "action")
                .order_by("pk"),
            ),
        )
    )


def extract(incident):
    stream = incident.stream
    require((stream.source, stream.detector) in STREAMS)
    jobs = [a.detection for a in incident.alerts.all()]
    require(0 < len(jobs) <= 32)
    start = int(incident.bucket.timestamp())
    times = []
    ids = set()
    for job in jobs:
        require(
            job.stream_id == stream.pk
            and job.state == "complete"
            and isinstance(job.event_ids, list)
        )
        count = 3 if stream.source == "linux.auth" else 2
        require(len(job.event_ids) == count and len(set(job.event_ids)) == count)
        require(
            all(isinstance(key, str) and str(UUID(key)) == key for key in job.event_ids)
        )
        require(
            job.feature_version
            == ("auth-v1" if stream.source == "linux.auth" else "identity-v1")
        )
        t = int(job.observed.timestamp())
        require(start <= t < start + 1800)
        times.append(t)
        ids.update(job.event_ids)
    return features(stream.source, times, len(ids)), ids


def reviewed(incident, evidence):
    sample, ids = extract(incident)
    stream = incident.stream
    agent = stream.agent_id
    require(all((agent, key, stream.source) in evidence for key in ids))
    feedback = [r.pk for r in incident.timeline.all() if r.actor_id]
    label = disposition(incident)
    require(label in ("confirmed", "false_positive"))
    key = digest([str(incident.pk), sorted(ids), feedback, label, sample])
    return dict(
        key=key,
        at=int(incident.bucket.timestamp()),
        host=digest(str(agent))[:16],
        y=int(label == "confirmed"),
        sample=sample,
        normal=False,
    ), {(agent, i) for i in ids}


def evidence_for(batch):
    ids = set()
    agents = set()
    for row in batch:
        try:
            _, keys = extract(row)
        except (TypeError, KeyError, ValueError):
            continue
        agents.add(row.stream.agent_id)
        ids.update(keys)
    return set(
        (agent, str(key), source)
        for agent, key, source in Delivery.objects.filter(
            Q(
                document__source="linux.auth",
                document__event_type="auth.failure",
                document__parser_version="linux-file-2",
            )
            | Q(
                document__source="linux.network",
                document__event_type__in=[
                    "network.snapshot",
                    "network.identity_change",
                ],
                document__parser_version="network-v1",
            ),
            event_id__in=ids,
            agent_id__in=agents,
            state="indexed",
        ).values_list("agent_id", "event_id", "document__source")
    )


def collect(workspace, family):
    demo = Demo.objects.filter(workspace_id=workspace).first()
    if demo:
        return "synthetic", fixture(demo.size), {}
    counts = Counter()
    total = Incident.objects.filter(stream__agent__workspace_id=workspace).count()
    if total > MAX_ROWS:
        raise Skip("More than 2000 incidents. Review retention before training")
    rows = []
    seen = set()
    found = 0
    authorized = dict(
        NormalReview.objects.filter(
            incident__stream__agent__workspace_id=workspace
        ).values_list("incident_id", "fingerprint")
    )
    ordered = incidents(workspace).order_by("bucket", "id")
    for offset in range(0, total, 64):
        batch = list(ordered[offset : offset + 64])
        found += len(batch)
        evidence = evidence_for(batch)
        for row in batch:
            reason = disposition(row)
            if reason not in {"confirmed", "false_positive"}:
                counts[reason] += 1
                continue
            try:
                record, keys = reviewed(row, evidence)
                validate([record])
            except (ValueError, TypeError, KeyError):
                counts["malformed_or_missing"] += 1
                continue
            if seen.intersection(keys):
                counts["overlapping_evidence"] += 1
                continue
            seen.update(keys)
            record["normal"] = (
                family == "autoencoder"
                and not record["y"]
                and authorized.get(row.pk) == record["key"]
            )
            rows.append(record)
    if total > found:
        counts["oversized"] = total - found
    return "local", rows, dict(counts)
