"""Offline rules over acknowledged receipts. One bounded transaction per decision."""

from datetime import datetime, timedelta
from statistics import median
from uuid import uuid4

from agents.models import Agent, HealthSample
from django.db import transaction
from django.utils import timezone
from incidents.correlation import correlate
from network.models import ServiceFinding
from network.reports import evidence
from telemetry.models import Delivery

from .models import RuleEvidence, ScoreJob, Stream


def record(
    agent,
    source,
    detector,
    observed,
    reason,
    facts,
    *,
    finding=None,
    delivery=None,
    alert=True,
    confidence="high",
):
    now = timezone.now()
    stream, _ = Stream.objects.get_or_create(
        agent=agent, source=source, detector=detector
    )
    if delivery is None:
        key = str(uuid4())
        delivery = Delivery.objects.create(
            agent=agent,
            event_id=key,
            document=dict(
                agent_id=str(agent.pk),
                workspace_id=agent.workspace_id,
                event_id=key,
                schema_version="1",
                parser_version="ops-v1",
                source=source,
                observed_at_utc=observed.isoformat(),
                ingested_at_utc=now.isoformat(),
                event_type=detector,
                severity="warning" if alert else "info",
                message=reason,
                attributes={},
            ),
        )
    job = ScoreJob.objects.create(
        stream=stream,
        last=delivery,
        event_ids=[str(delivery.event_id)],
        observed=observed,
        scored_at=now,
        state="complete",
        version="ops-v1",
        feature_version="receipts-v1",
        score_type="rule_match",
        score=int(alert),
        threshold=1,
        attempts=1,
        rationale=reason,
    )
    RuleEvidence.objects.create(
        job=job,
        finding=finding,
        confidence=confidence,
        facts=facts,
        enrichment="pending" if finding else "insufficient_evidence",
    )
    correlate(job)
    return job


def continuous(row, previous):
    interval = row.policy["interval"]
    last = row.observed
    for item in previous:
        dt = (last - item.observed).total_seconds()
        if not 0 < dt <= interval * 1.5 or item.policy != row.policy:
            break
        yield item
        last = item.observed


def decide(row, previous, baseline):
    """Sustained uses elapsed time, never a sample count. Compare only past data."""
    if row.policy["maintenance"]:
        return "maintenance", []
    history = list(continuous(row, previous))
    triggers = []
    for metric in ("cpu", "memory"):
        value = row.data[metric]
        limit = row.policy[metric]
        duration = row.policy["duration"]
        if value > limit:
            span = [row]
            for sample in history:
                if sample.data[metric] <= limit:
                    break
                span.append(sample)
                if (row.observed - sample.observed).total_seconds() >= duration * 60:
                    triggers.append(
                        (
                            metric,
                            "sustained",
                            f"{metric.upper()} above {limit}% for at least {duration} min",
                            span,
                        )
                    )
                    break
        # A rolling reference is descriptive only. Never promote this to a learned baseline.
        recent = history[:12]
        if (
            baseline
            and baseline.get("policy") == row.policy
            and datetime.fromisoformat(baseline["until"]) < row.observed
        ):
            center, spread = baseline[metric]
            basis = "reviewed median"
        elif len(recent) >= 6 and all(r.outcome == "normal" for r in recent):
            values = [r.data[metric] for r in recent]
            center = median(values)
            spread = median(abs(v - center) for v in values)
            basis = "recent median"
        else:
            continue
        if value <= limit and value - center >= max(20, 6 * spread):
            triggers.append(
                (
                    metric,
                    "spike",
                    f"{metric.upper()} {value:g}% vs {basis} {center:g}%",
                    [row, *recent],
                )
            )
    return "alert" if triggers else "normal", triggers


@transaction.atomic
def health():
    row = (
        HealthSample.objects.select_for_update(skip_locked=True)
        .filter(outcome="pending")
        .order_by("observed", "pk")
        .first()
    )
    if not row:
        return False
    agent = Agent.objects.select_for_update().get(pk=row.agent_id)
    past = agent.samples.filter(observed__lt=row.observed).order_by("-observed", "-pk")[
        :90
    ]
    if (
        agent.samples.exclude(outcome="pending")
        .filter(observed__gte=row.observed)
        .exists()
    ):
        row.outcome = "late"
        row.save(update_fields=["outcome"])
        return True
    baseline = getattr(getattr(agent, "monitor", None), "baseline", {})
    if baseline and row.observed <= datetime.fromisoformat(baseline["end"]):
        baseline = {}
    row.outcome, triggers = decide(row, past, baseline)
    source = "fixture" if row.policy["fixture"] else "linux.health"
    fired = False
    for metric, kind, reason, rows in triggers:
        detector = f"{metric}_{kind}"
        if ScoreJob.objects.filter(
            stream__agent=agent,
            stream__source=source,
            stream__detector=detector,
            observed__gt=row.observed - timedelta(minutes=15),
            observed__lte=row.observed,
        ).exists():
            continue
        facts = dict(
            reference=baseline.get("version") if "reviewed median" in reason else None,
            metric=metric,
            reading=row.data[metric],
            limit=row.policy[metric],
            duration=row.policy["duration"],
            samples=[str(r.sample_id) for r in rows],
            start=rows[-1].observed.isoformat(),
            end=row.observed.isoformat(),
        )
        record(
            agent,
            source,
            detector,
            row.observed,
            reason,
            facts,
            confidence="medium" if kind == "spike" else "high",
        )
        agent.samples.filter(pk__in=[r.pk for r in rows]).update(protected=True)
        fired = True
    if triggers and not fired:
        row.outcome = "cooldown"
    row.save(update_fields=["outcome"])
    return True


@transaction.atomic
def service():
    finding = (
        ServiceFinding.objects.select_for_update(skip_locked=True, of=("self",))
        .filter(assessment__isnull=True, after__asset__agent__isnull=False)
        .select_related("before", "after__asset__agent")
        .order_by("created", "pk")
        .first()
    )
    if not finding:
        return False
    asset = finding.after.asset
    if asset.agent.workspace_id != asset.workspace_id or not evidence(finding, False):
        raise ValueError("Inconsistent service evidence")
    source = "fixture" if asset.fixture else "inventory"
    facts = dict(
        finding=str(finding.pk),
        before=str(finding.before_id),
        after=str(finding.after_id),
        prior="closed",
        state="open",
        exposure=asset.exposure,
        role=asset.role,
        reachability=asset.reachability,
    )
    record(
        asset.agent,
        source,
        "service_open",
        finding.after.reported,
        f"Confirmed closed to open transition. Exposure {asset.exposure}. Reachability {asset.reachability}.",
        facts,
        finding=finding,
        alert=asset.exposure != "expected",
    )
    return True


@transaction.atomic
def application():
    delivery = (
        Delivery.objects.select_for_update(skip_locked=True, of=("self",))
        .filter(
            document__event_type="app.sql_signal",
            document__source__in=["linux.app", "fixture"],
            scorejob__isnull=True,
        )
        .order_by("pk")
        .first()
    )
    if not delivery:
        return False
    agent = Agent.objects.select_for_update().get(pk=delivery.agent_id)
    source = delivery.document["source"]
    when = datetime.fromisoformat(delivery.document["observed_at_utc"])
    recent = ScoreJob.objects.filter(
        stream__agent=agent,
        stream__source=source,
        stream__detector="application_signal",
        observed__gt=when - timedelta(minutes=5),
        observed__lte=when,
        score=1,
    ).exists()
    corroborating = list(
        Delivery.objects.filter(
            agent=agent,
            document__source__in=["linux.auth", "linux.app", "fixture"],
            document__severity__in=["warning", "error", "critical"],
        )
        .exclude(pk=delivery.pk)
        .order_by("-pk")[:8]
        .values_list("event_id", flat=True)
    )
    record(
        agent,
        source,
        "application_signal",
        when,
        "Application log flagged possible SQL injection. Impact and affected product are unknown.",
        dict(
            signal="application warning",
            impact="unknown",
            cooldown=recent,
            corroborating=[str(k) for k in corroborating],
        ),
        delivery=delivery,
        alert=not recent,
        confidence="low",
    )
    return True
