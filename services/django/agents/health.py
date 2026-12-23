from datetime import timedelta

from django.db import transaction
from django.db.models import Count
from django.db.models.fields.json import KeyTextTransform
from django.db.models.functions import Substr, TruncDate
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.cache import never_cache
from incidents.views import page_data
from rest_framework.decorators import api_view, authentication_classes, throttle_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from telemetry.models import Delivery

from python_agent.health import validate

from .auth import AgentKey, locked_agent
from .models import HealthSample, Monitor
from .monitor import snapshot
from .views import AgentInfo, info, visible


class HealthThrottle(UserRateThrottle):
    scope = "health"
    rate = "6/min"


@api_view(["POST"])
@authentication_classes([AgentKey])
@throttle_classes([UserRateThrottle, HealthThrottle])
@transaction.atomic
def receive(request, pk):
    if request.user.pk != pk:
        raise PermissionDenied()
    try:
        observed = validate(request.data)
    except (ValueError, TypeError, OverflowError, RecursionError):
        raise ValidationError("Invalid health sample.") from None
    agent = locked_agent(request)
    policy = getattr(agent, "monitor", None) or Monitor(agent=agent)
    row, new = HealthSample.objects.get_or_create(
        agent=agent,
        sample_id=request.data["id"],
        defaults={
            "observed": observed,
            "data": request.data,
            "policy": snapshot(policy, observed),
            "outcome": "pending",
        },
    )
    if not new and row.data != request.data:
        return Response({"detail": "Conflicting sample."}, status=409)
    agent.last_seen = timezone.now()
    agent.save(update_fields=["last_seen"])
    return Response(
        {"id": row.sample_id, "interval": policy.interval}, status=202 if new else 200
    )


def daily(agent, now):
    start = now.date() - timedelta(days=6)
    days = {
        str(start + timedelta(days=i)): dict(samples=0, events=0, fixtures=0)
        for i in range(7)
    }
    for row in (
        agent.samples.filter(received__date__gte=start)
        .annotate(day=TruncDate("received"))
        .values("day")
        .annotate(total=Count("pk"))
    ):
        days[str(row["day"])]["samples"] = row["total"]
    events = (
        Delivery.objects.filter(agent=agent)
        .annotate(
            day=Substr(KeyTextTransform("ingested_at_utc", "document"), 1, 10),
            source=KeyTextTransform("source", "document"),
        )
        .filter(day__gte=str(start))
    )
    for row in events.values("day", "source").annotate(total=Count("pk")):
        if row["day"] in days:
            days[row["day"]][
                "fixtures" if row["source"] == "fixture" else "events"
            ] += row["total"]
    return [dict(day=day, **counts) for day, counts in days.items()]


@never_cache
@api_view(["GET"])
def history(request, pk):
    agent = get_object_or_404(visible(request.user), pk=pk)
    context = info(request)
    admin = agent.workspace_id in context["admins"]
    now = timezone.now()

    def render(sample):
        item = sample.data.copy()
        router = item.get("router")
        if router is not None:
            item["router"] = {
                "observed": router["observed"],
                "count": len(router["devices"]),
                "devices": router["devices"] if admin else None,
            }
        if not admin:
            item["gateways"] = ["masked"] * len(item["gateways"])
        return {**item, "received": sample.received}

    page = page_data(request, agent.samples.order_by("-observed", "-pk"), render)
    state = (
        "revoked"
        if not agent.key_digest
        else "never"
        if not agent.last_seen
        else "recent"
        if now - agent.last_seen
        <= timedelta(
            seconds=2 * getattr(getattr(agent, "monitor", None), "interval", 60) + 15
        )
        else "stale"
    )
    return Response(
        dict(
            **page,
            agent=AgentInfo(agent, context=context).data,
            heartbeat=state,
            daily=daily(agent, now),
        )
    )
