from uuid import uuid4

from accounts.models import User
from detection.models import ScoreJob, Stream
from django.db import models


class Incident(models.Model):
    class Status(models.TextChoices):
        OPEN = "open"
        INVESTIGATING = "investigating"
        RESOLVED = "resolved"

    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    stream = models.ForeignKey(Stream, on_delete=models.PROTECT)
    bucket = models.DateTimeField()
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True, db_index=True)
    severity = models.CharField(max_length=12)
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.OPEN
    )
    owner = models.ForeignKey(User, on_delete=models.PROTECT, null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["stream", "bucket"], name="one_incident_per_bucket"
            )
        ]


class Alert(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    detection = models.OneToOneField(ScoreJob, on_delete=models.PROTECT)
    incident = models.ForeignKey(
        Incident, on_delete=models.PROTECT, related_name="alerts"
    )
    created = models.DateTimeField(auto_now_add=True, db_index=True)


class Activity(models.Model):
    class Decision(models.TextChoices):
        CONFIRMED = "confirmed"
        FALSE_POSITIVE = "false_positive"
        EXPECTED = "expected"
        UNCERTAIN = "uncertain"

    incident = models.ForeignKey(
        Incident, on_delete=models.PROTECT, related_name="timeline"
    )
    alert = models.OneToOneField(Alert, on_delete=models.PROTECT, null=True)
    actor = models.ForeignKey(User, on_delete=models.PROTECT, null=True)
    at = models.DateTimeField(auto_now_add=True)
    action = models.CharField(max_length=32)
    request_id = models.UUIDField(null=True)
    decision = models.CharField(max_length=16, choices=Decision.choices, blank=True)
    note = models.CharField(max_length=500, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["incident", "actor", "request_id"], name="one_review_request"
            )
        ]
        indexes = [models.Index(fields=["incident", "at"])]
