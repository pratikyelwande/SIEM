"""Reproducible offline health fixture for a disposable workspace."""

import os
import resource
import time
from datetime import timedelta
from uuid import UUID, uuid4

from accounts.models import Workspace
from agents.models import Agent, HealthSample, Monitor
from agents.monitor import snapshot
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from incidents.models import Alert

from detection.operations import health
from python_agent.health import validate


class Command(BaseCommand):
    help = "Replay a synthetic series. Without an enrolled fixture UUID the transaction rolls back."

    def add_arguments(self, parser):
        parser.add_argument("--workspace-id", type=int, required=True)
        parser.add_argument("--fixture-agent", type=UUID)
        parser.add_argument("--interval", choices=[60, 300], type=int, default=60)

    @transaction.atomic
    def handle(self, workspace_id, fixture_agent, interval, **options):
        if os.environ.get("SIEM_DISPOSABLE_TEST") != "yes":
            raise CommandError("Disposable fixture environment required.")
        ws = Workspace.objects.get(pk=workspace_id)
        if fixture_agent:
            agent = Agent.objects.select_for_update().get(
                pk=fixture_agent,
                workspace=ws,
                kind="virtual",
                name__startswith="Fixture · ",
            )
            if agent.samples.exists() or hasattr(agent, "monitor"):
                raise CommandError(
                    "Choose a fresh fixture VM. No existing policy or samples can be replaced."
                )
        else:
            agent = Agent.objects.create(
                workspace=ws, kind="virtual", name="Fixture · Measurement"
            )
        if HealthSample.objects.filter(outcome="pending").exists():
            raise CommandError("Drain existing work first. Stop competing workers.")
        policy = Monitor.objects.create(agent=agent, interval=interval, fixture=True)
        series = [(12, 20)] * 7 + [(48, 20)] + [(12, 91)] * (300 // interval + 1)
        start = timezone.now() - timedelta(seconds=(len(series) - 1) * interval)
        launched = time.monotonic()
        cpu = time.process_time()
        for i, (usage, memory) in enumerate(series):
            observed = start + timedelta(seconds=i * interval)
            data = dict(
                id=str(uuid4()),
                observed=observed.isoformat(),
                cpu=usage,
                memory=memory,
                disk=34,
                memory_bytes=8192,
                processes=17,
                running=2,
                connections=None,
                interface="lab0",
                link="up",
                gateways=[],
                signal_dbm=None,
                rx_bytes=1000 + i * 40,
                tx_bytes=300 + i * 20,
                connectivity="disabled",
                latency_ms=None,
                router=None,
            )
            validate(data)
            HealthSample.objects.create(
                agent=agent,
                sample_id=data["id"],
                observed=observed,
                data=data,
                policy=snapshot(policy, observed),
                outcome="pending",
            )
            if not health():
                raise CommandError("Worker unavailable.")
        alerts = Alert.objects.filter(
            detection__stream__agent=agent,
            detection__stream__detector__in=[
                "cpu_spike",
                "memory_sustained",
                "memory_spike",
                "cpu_sustained",
            ],
        ).select_related("detection__stream")
        delays = {}
        for a in alerts:
            row = agent.samples.get(observed=a.detection.observed)
            delays[a.detection.stream.detector] = round(
                1000 * (a.created - row.received).total_seconds(), 2
            )
        if len(alerts) != 2 or set(delays) != {"cpu_spike", "memory_sustained"}:
            raise CommandError("Unexpected rule outcomes.")
        self.stdout.write(
            f"Fixture {interval}s · {len(series)} readings · 2 alerts · final receipt to alert ms {delays} · worker CPU {time.process_time() - cpu:.3f}s · elapsed {time.monotonic() - launched:.3f}s · max RSS {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.1f} MiB"
        )
        if not fixture_agent:
            transaction.set_rollback(True)
