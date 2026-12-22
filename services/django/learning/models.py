from uuid import uuid4

from accounts.models import User, Workspace
from django.db import models
from django.utils import timezone
from incidents.models import Incident


class Demo(models.Model):
    workspace = models.OneToOneField(Workspace, on_delete=models.PROTECT)
    size = models.PositiveIntegerField(default=100)


class NormalReview(models.Model):
    incident = models.OneToOneField(Incident, on_delete=models.PROTECT)
    fingerprint = models.CharField(max_length=64)
    actor = models.ForeignKey(User, on_delete=models.PROTECT)
    at = models.DateTimeField(auto_now=True)


class Policy(models.Model):
    workspace = models.ForeignKey(Workspace, on_delete=models.PROTECT)
    family = models.CharField(max_length=20)
    enabled = models.BooleanField(default=False)
    hours = models.PositiveIntegerField(default=0)
    due = models.DateTimeField(default=timezone.now)
    frozen = models.JSONField(default=list)
    cutoff = models.BigIntegerField(default=0)
    generation = models.PositiveIntegerField(default=0)
    champion = models.ForeignKey(
        "ModelVersion", null=True, on_delete=models.PROTECT, related_name="+"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["workspace", "family"], name="unique_learning_policy"
            )
        ]


class DatasetSnapshot(models.Model):
    digest = models.CharField(primary_key=True, max_length=64)
    policy = models.ForeignKey(Policy, on_delete=models.PROTECT)
    manifest = models.JSONField()
    created = models.DateTimeField(auto_now_add=True)


class TrainingRun(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4)
    policy = models.ForeignKey(Policy, on_delete=models.PROTECT, related_name="runs")
    requester = models.ForeignKey(User, null=True, on_delete=models.PROTECT)
    created = models.DateTimeField(auto_now_add=True)
    started = models.DateTimeField(null=True)
    finished = models.DateTimeField(null=True)
    status = models.CharField(max_length=16, default="queued")
    reason = models.CharField(max_length=180, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    cancelled = models.BooleanField(default=False)
    snapshot = models.ForeignKey(DatasetSnapshot, null=True, on_delete=models.PROTECT)
    config = models.JSONField()
    generation = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-created", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["policy"],
                condition=models.Q(status__in=["queued", "running"]),
                name="one_active_training_run",
            )
        ]
        indexes = [models.Index(fields=["status", "created"])]


class DriftReport(models.Model):
    run = models.OneToOneField(
        TrainingRun, on_delete=models.PROTECT, related_name="drift"
    )
    report = models.JSONField()


class ModelVersion(models.Model):
    digest = models.CharField(primary_key=True, max_length=64)
    run = models.OneToOneField(
        TrainingRun, on_delete=models.PROTECT, related_name="model"
    )
    card = models.JSONField()
    verdict = models.CharField(max_length=12)
    created = models.DateTimeField(auto_now_add=True)


class EvaluationResult(models.Model):
    version = models.OneToOneField(
        ModelVersion, on_delete=models.PROTECT, related_name="evaluation"
    )
    candidate = models.JSONField()
    champion = models.JSONField(null=True)
    compared = models.CharField(max_length=64, blank=True)
    reasons = models.JSONField(default=list)


class DeploymentHistory(models.Model):
    policy = models.ForeignKey(
        Policy, on_delete=models.PROTECT, related_name="deployments"
    )
    actor = models.ForeignKey(User, on_delete=models.PROTECT)
    at = models.DateTimeField(auto_now_add=True)
    action = models.CharField(max_length=12)
    previous = models.ForeignKey(
        ModelVersion, null=True, on_delete=models.PROTECT, related_name="+"
    )
    current = models.ForeignKey(
        ModelVersion, null=True, on_delete=models.PROTECT, related_name="+"
    )
    generation = models.PositiveIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["policy", "generation"], name="one_learning_generation"
            )
        ]


class Prediction(models.Model):
    version = models.ForeignKey(ModelVersion, on_delete=models.PROTECT)
    incident = models.ForeignKey(Incident, on_delete=models.PROTECT, null=True)
    at = models.DateTimeField(auto_now_add=True)
    score = models.FloatField(null=True)
    latency_ms = models.FloatField()

    class Meta:
        indexes = [models.Index(fields=["version", "-at"])]
