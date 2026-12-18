from accounts.models import Audit
from detection.queue import RULE

from .models import Activity, Alert, Incident


def correlate(job):
    """Called once under the scoring lease and transaction, never by the browser."""
    if job.score < job.threshold:
        return
    # Fixed UTC buckets are stable even if delayed jobs finish out of order.
    bucket = job.observed.replace(
        minute=job.observed.minute // 30 * 30, second=0, microsecond=0
    )
    incident, created = Incident.objects.select_for_update().get_or_create(
        stream=job.stream,
        bucket=bucket,
        defaults={"severity": "high" if job.stream.detector == RULE else "medium"},
    )
    alert = Alert.objects.create(incident=incident, detection=job)
    action = "created" if created else "correlated"
    if incident.status == Incident.Status.RESOLVED:
        action = "reopened"
        incident.status = Incident.Status.OPEN
        incident.owner = None
    incident.save()
    Activity.objects.create(incident=incident, action=action, alert=alert)
    Audit.objects.create(
        actor=None,
        workspace_id=job.stream.agent.workspace_id,
        action="incident." + action,
        target=str(incident.pk),
    )
