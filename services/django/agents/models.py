import hashlib
import secrets
from uuid import uuid4

from accounts.models import Workspace
from django.db import models


class Agent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.PROTECT)
    name = models.CharField(max_length=100)
    kind = models.CharField(
        max_length=16,
        default="unknown",
        choices=[
            (v, v) for v in ("unknown", "local", "physical", "virtual", "aws", "cloud")
        ],
    )
    endpoint = models.CharField(max_length=253, blank=True)
    registered_at = models.DateTimeField(auto_now_add=True)
    last_seen = models.DateTimeField(null=True)
    key_digest = models.CharField(max_length=64, unique=True, null=True, editable=False)

    def issue(self):
        token = secrets.token_urlsafe(32)
        self.key_digest = hashlib.sha256(token.encode()).hexdigest()
        return token

    @property
    def is_authenticated(self):
        return True


class HealthSample(models.Model):
    policy = models.JSONField(default=dict)
    outcome = models.CharField(max_length=32, default="legacy", db_index=True)
    protected = models.BooleanField(default=False)
    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name="samples")
    sample_id = models.UUIDField()
    observed = models.DateTimeField()
    data = models.JSONField()
    received = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["agent", "sample_id"], name="one_health_sample"
            )
        ]
        indexes = [models.Index(fields=["agent", "-observed"])]


class Monitor(models.Model):
    agent = models.OneToOneField(Agent, on_delete=models.PROTECT)
    interval = models.PositiveSmallIntegerField(default=60)
    cpu = models.PositiveSmallIntegerField(default=80)
    memory = models.PositiveSmallIntegerField(default=85)
    duration = models.PositiveSmallIntegerField(default=5)
    fixture = models.BooleanField(default=False)
    maintenance_start = models.DateTimeField(null=True)
    maintenance_end = models.DateTimeField(null=True)
    baseline = models.JSONField(default=dict)


class BaselineReview(models.Model):
    version = models.CharField(max_length=64, primary_key=True)
    agent = models.ForeignKey(Agent, on_delete=models.PROTECT)
    summary = models.JSONField()
    approved = models.DateTimeField(auto_now_add=True)
    operator_uid = models.PositiveIntegerField()
