from uuid import uuid4

from agents.models import Agent
from django.db import models
from django.utils import timezone
from telemetry.models import Delivery


class Stream(models.Model):
    """A bounded partial window. The agent row serializes writes across batches."""

    agent = models.ForeignKey(Agent, on_delete=models.PROTECT)
    source = models.CharField(max_length=16)
    detector = models.CharField(max_length=32)
    buffered = models.JSONField(default=list)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["agent", "source", "detector"], name="unique_score_stream"
            )
        ]


class ScoreJob(models.Model):
    class State(models.TextChoices):
        PENDING = "pending"
        RUNNING = "running"
        COMPLETE = "complete"
        FAILED = "failed"

    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    stream = models.ForeignKey(Stream, on_delete=models.PROTECT)
    last = models.OneToOneField(Delivery, on_delete=models.PROTECT)
    event_ids = models.JSONField()
    observed = models.DateTimeField()
    created = models.DateTimeField(auto_now_add=True)
    state = models.CharField(
        max_length=10, choices=State.choices, default=State.PENDING
    )
    due = models.DateTimeField(default=timezone.now)
    lease = models.UUIDField(null=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    error = models.CharField(max_length=100, blank=True)
    version = models.CharField(max_length=64, blank=True)
    feature_version = models.CharField(max_length=40)
    scored_at = models.DateTimeField(null=True)
    score_type = models.CharField(max_length=40, blank=True)
    score = models.FloatField(null=True)
    threshold = models.FloatField(null=True)
    unknown_tokens = models.PositiveSmallIntegerField(null=True)
    rationale = models.CharField(max_length=200, blank=True)

    class Meta:
        indexes = [models.Index(fields=["state", "due"])]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(
                        state="complete",
                        score__isnull=False,
                        threshold__isnull=False,
                        scored_at__isnull=False,
                    )
                    | models.Q(
                        state__in=["pending", "running", "failed"],
                        score__isnull=True,
                        threshold__isnull=True,
                        scored_at__isnull=True,
                    )
                ),
                name="only_finished_jobs_have_scores",
            )
        ]

    def evidence(self):
        records = Delivery.objects.filter(
            agent_id=self.stream.agent_id, event_id__in=self.event_ids
        )
        by_id = {str(row.event_id): row for row in records}
        if len(by_id) != len(self.event_ids):
            raise Delivery.DoesNotExist("Incomplete scoring evidence")
        return [by_id[key] for key in self.event_ids]


class RuleEvidence(models.Model):
    """Bounded categorical evidence for a local decision."""

    job = models.OneToOneField(
        ScoreJob, on_delete=models.PROTECT, related_name="context"
    )
    finding = models.OneToOneField(
        "network.ServiceFinding",
        null=True,
        on_delete=models.PROTECT,
        related_name="assessment",
    )
    facts = models.JSONField(default=dict)
    confidence = models.CharField(max_length=12)
    enrichment = models.CharField(max_length=32, default="insufficient_evidence")
    advisories = models.JSONField(default=list)
