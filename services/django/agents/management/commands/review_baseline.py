"""Preview or explicitly pin a reviewed normal window as a robust reference."""

import json
import os
import resource
import time
from datetime import datetime, timedelta
from statistics import median
from uuid import UUID

from accounts.models import Audit
from detection.operations import decide
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from incidents.models import Incident

from agents.models import Agent, BaselineReview, Monitor
from agents.monitor import snapshot
from ml.triage import digest


def candidate(agent, policy, start, end):
    if not (
        start
        and end
        and start.tzinfo
        and end.tzinfo
        and end <= timezone.now()
        and timedelta(days=2) <= end - start <= timedelta(days=7)
    ):
        raise CommandError(
            "Choose a completed 2–7 day window with explicit UTC offsets."
        )
    if policy.fixture or not agent.key_digest:
        raise CommandError(
            "Only enrolled non-fixture hosts can have a reviewed baseline."
        )
    cases = Incident.objects.filter(stream__agent=agent)
    if (
        cases.exclude(status="resolved").exists()
        or cases.filter(alerts__detection__observed__range=(start, end)).exists()
    ):
        raise CommandError("Open incident or overlapping alert. Review another window.")
    rows = list(
        agent.samples.filter(observed__range=(start, end)).order_by("observed")[:10100]
    )
    step = policy.interval
    config = snapshot(policy, start)
    if (
        len(rows) < 2 * 86400 // step
        or (rows[0].observed - start).total_seconds() > step
        or (end - rows[-1].observed).total_seconds() > step
        or config["maintenance"]
    ):
        raise CommandError("Not enough continuous readings.")
    for i, row in enumerate(rows):
        if (
            row.policy != config
            or row.outcome != "normal"
            or row.protected
            or abs((row.received - row.observed).total_seconds()) > step * 1.5
            or (
                i
                and not 0.5 * step
                <= (row.observed - rows[i - 1].observed).total_seconds()
                <= 1.5 * step
            )
            or any(row.data[k] > config[k] for k in ("cpu", "memory"))
        ):
            raise CommandError(
                "Exclude gaps, delayed samples, alerts, policy changes and maintenance."
            )
    split = len(rows) // 2
    summary = dict(
        method="median-mad-v1",
        policy=config,
        count=split,
        validation=len(rows) - split,
        start=rows[0].observed.isoformat(),
        until=rows[split - 1].observed.isoformat(),
        end=rows[-1].observed.isoformat(),
    )
    for metric in ("cpu", "memory"):
        values = [r.data[metric] for r in rows[:split]]
        center = median(values)
        summary[metric] = [center, median(abs(x - center) for x in values)]
    # These are reviewed-normal samples. A trigger is a potential false alert.
    eval_cpu = time.process_time()
    delays_by_mode = {}
    for key, reference in (("rules", {}), ("candidate", summary)):
        delays = []
        triggers = 0
        for i in range(split, len(rows)):
            outcome, fired = decide(
                rows[i], reversed(rows[max(i - 12, 0) : i]), reference
            )
            if fired:
                triggers += 1
                delays.append(
                    max(
                        0.0,
                        (rows[i].observed - fired[0][3][-1].observed).total_seconds(),
                    )
                )
        summary[key] = triggers
        delays_by_mode[f"{key}_delay_s"] = round(median(delays), 2) if delays else None
    cost = dict(
        **delays_by_mode,
        eval_cpu_ms=round((time.process_time() - eval_cpu) * 1000, 2),
        max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )
    summary["version"] = digest(
        [
            str(agent.pk),
            agent.workspace_id,
            summary,
            [
                [
                    str(r.sample_id),
                    r.observed.isoformat(),
                    r.data["cpu"],
                    r.data["memory"],
                ]
                for r in rows
            ],
        ]
    )
    return summary, cost


class Command(BaseCommand):
    help = "Review normal history offline. Only --approve VERSION pins it. --withdraw VERSION returns to rules."

    def add_arguments(self, parser):
        parser.add_argument("--workspace-id", type=int, required=True)
        parser.add_argument("--agent-id", type=UUID, required=True)
        for key in ("start", "end"):
            parser.add_argument("--" + key, type=datetime.fromisoformat)
        action = parser.add_mutually_exclusive_group()
        action.add_argument("--approve")
        action.add_argument("--withdraw")

    @transaction.atomic
    def handle(self, workspace_id, agent_id, start, end, approve, withdraw, **opts):
        agent = (
            Agent.objects.select_for_update()
            .filter(pk=agent_id, workspace_id=workspace_id)
            .first()
        )
        if not agent:
            raise CommandError("Agent unavailable in workspace.")
        policy = getattr(agent, "monitor", None) or Monitor(agent=agent)
        if withdraw:
            if policy.baseline.get("version") != withdraw:
                raise CommandError("Active version has changed.")
            policy.baseline = {}
            action = "baseline.withdraw"
        else:
            summary, cost = candidate(agent, policy, start, end)
            self.stdout.write(json.dumps({**summary, **cost}, sort_keys=True))
            if not approve:
                return
            if approve != summary["version"] or summary["candidate"] > summary["rules"]:
                raise CommandError(
                    "Changed evidence or more triggers than rules. Approval denied."
                )
            if policy.baseline:
                raise CommandError("Withdraw the currently pinned reference first.")
            BaselineReview.objects.get_or_create(
                version=approve,
                agent=agent,
                defaults=dict(summary=summary, operator_uid=os.getuid()),
            )
            policy.baseline = summary
            action = "baseline.approve"
        policy.save()
        Audit.objects.create(
            workspace_id=workspace_id, action=action, target=withdraw or approve
        )
        self.stdout.write(action)
