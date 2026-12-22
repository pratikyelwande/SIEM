from uuid import uuid4

from accounts.models import User, Workspace
from django.db import models
from incidents.models import Alert, Incident


class Collection(models.Model):
    """The only allowed snapshot for a workspace. Empty pins revoke retrieval."""

    workspace = models.OneToOneField(Workspace, on_delete=models.PROTECT)
    encoder = models.CharField(max_length=100)
    pins = models.JSONField(default=dict)
    updated = models.DateTimeField(auto_now=True)


class Investigation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    incident = models.ForeignKey(Incident, on_delete=models.PROTECT)
    alert = models.ForeignKey(Alert, on_delete=models.PROTECT)
    actor = models.ForeignKey(User, on_delete=models.PROTECT)
    created = models.DateTimeField(auto_now_add=True)
    question = models.CharField(max_length=240)
    request_id = models.UUIDField()
    report = models.JSONField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["actor", "incident", "request_id"],
                name="one_investigation_request",
            )
        ]
        indexes = [models.Index(fields=["incident", "created"])]
