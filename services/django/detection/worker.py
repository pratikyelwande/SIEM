from datetime import timedelta
from uuid import uuid4

from django.db import transaction
from django.utils import timezone
from incidents.correlation import correlate
from telemetry.models import Delivery

from .models import ScoreJob
from .queue import IDENTITY, TRANSFORMER
from .scoring import Unavailable, configured_version, score

MAX_ATTEMPTS = 5


@transaction.atomic
def claim():
    job = (
        ScoreJob.objects.select_for_update(skip_locked=True, of=("self",))
        .select_related("stream", "stream__agent")
        .filter(state__in=["pending", "running"], due__lte=timezone.now())
        .order_by("due", "pk")
        .first()
    )
    if not job:
        return None
    if job.attempts >= MAX_ATTEMPTS:
        job.state = "failed"
        job.error = "Final scoring lease expired"
        job.lease = None
        job.save()
        return job
    if job.stream.detector == TRANSFORMER and not job.version:
        job.version = configured_version()
    job.attempts += 1
    job.state = "running"
    job.lease = uuid4()
    job.due = timezone.now() + timedelta(seconds=60)
    job.save()
    return job


@transaction.atomic
def finish(job, result):
    current = (
        ScoreJob.objects.select_for_update()
        .filter(pk=job.pk, state="running", lease=job.lease)
        .first()
    )
    if not current:
        return False
    current.state = "complete"
    current.score = result.score
    current.threshold = result.threshold
    current.score_type = result.score_type
    current.unknown_tokens = result.unknown_tokens
    current.rationale = result.rationale
    current.scored_at = timezone.now()
    current.error = ""
    current.lease = None
    current.save()
    correlate(current)
    return True


def deliver():
    job = claim()
    if not job:
        return None
    if job.state == "failed":
        return False
    owned = ScoreJob.objects.filter(pk=job.pk, state="running", lease=job.lease)
    try:
        records = job.evidence()
    except Delivery.DoesNotExist:
        owned.update(state="failed", lease=None, error="Incomplete scoring evidence")
        return False
    # V2 network comparisons use the immutable PostgreSQL snapshot pair.
    local_rule = job.stream.detector == IDENTITY and job.version == "network-rule-v2"
    if not local_rule and any(row.state != "indexed" for row in records):
        # Waiting for index acknowledgements is not an inference failure.
        failed = any(row.state == "failed" for row in records)
        owned.update(
            state="failed" if failed else "pending",
            attempts=job.attempts - 1,
            due=timezone.now() + timedelta(seconds=5),
            lease=None,
            error="Evidence indexing failed" if failed else "Waiting for indexing",
        )
        return False if failed else "waiting"
    try:
        result = score(job, records)
    except Unavailable as exc:
        owned.update(
            state="failed" if job.attempts >= MAX_ATTEMPTS else "pending",
            error=str(exc),
            lease=None,
            due=timezone.now() + timedelta(seconds=2**job.attempts),
        )
        return False
    return finish(job, result)
