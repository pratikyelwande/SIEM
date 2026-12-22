from agents.models import Agent
from django.db import models
from django.db.models.fields.json import KeyTextTransform
from django.utils import timezone


class Delivery(models.Model):
    class State(models.TextChoices):
        PENDING = "pending"
        INDEXED = "indexed"
        FAILED = "failed"

    agent = models.ForeignKey(Agent, on_delete=models.PROTECT)
    event_id = models.UUIDField()
    document = models.JSONField()
    state = models.CharField(max_length=8, choices=State.choices, default=State.PENDING)
    attempts = models.PositiveSmallIntegerField(default=0)
    due = models.DateTimeField(default=timezone.now)
    error = models.CharField(max_length=80, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["agent", "event_id"], name="one_delivery")
        ]
        indexes = [
            models.Index(fields=["state", "due"]),
            models.Index(
                "agent",
                KeyTextTransform("ingested_at_utc", "document"),
                name="receipt_agent_ingestion",
            ),
        ]
