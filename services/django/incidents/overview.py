"""Read-only workspace projections. No raw documents, addresses or credentials."""

from datetime import timedelta

from accounts.models import Audit, Membership
from agents.models import Agent
from detection.models import ScoreJob
from django.db.models import Count, Q
from django.db.models.fields.json import KeyTextTransform
from django.db.models.functions import Substr, TruncDay, TruncHour
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.cache import never_cache
from learning.models import Demo, Policy
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.response import Response
from telemetry.models import Delivery

from .models import Alert, Incident
from .views import page_data


class Window(serializers.Serializer):
    period = serializers.ChoiceField(choices=["day", "week"], default="day")


@never_cache
@api_view(["GET"])
def overview(request, workspace):
    get_object_or_404(request.user.memberships, workspace_id=workspace)
    params = Window(data=request.query_params)
    params.is_valid(raise_exception=True)
    period = params.validated_data["period"]
    now = timezone.now()
    end = now.replace(minute=0, second=0, microsecond=0)
    if period == "week":
        end = end.replace(hour=0)
        size, step, length, truncate = 7, timedelta(days=1), 10, TruncDay
    else:
        size, step, length, truncate = 24, timedelta(hours=1), 13, TruncHour
    start = end - (size - 1) * step
    bins = {}
    for i in range(size):
        at = start + i * step
        bins[at.isoformat()[:length]] = dict(at=at, events=0, fixtures=0, alerts=0)

    # Receipt timestamps are ISO UTC strings written by Django, never agent time.
    agents = Agent.objects.filter(workspace_id=workspace)
    receipts = (
        Delivery.objects.filter(agent__in=agents)
        .annotate(received=KeyTextTransform("ingested_at_utc", "document"))
        .filter(received__gte=start.isoformat(), received__lte=now.isoformat())
        .values(slot=Substr("received", 1, length))
        .annotate(
            total=Count("pk"),
            fixtures=Count("pk", filter=Q(document__source="fixture")),
        )
    )
    for row in receipts:
        if row["slot"] in bins:
            bins[row["slot"]].update(events=row["total"], fixtures=row["fixtures"])

    incidents = Incident.objects.filter(stream__agent__in=agents)
    alerts = Alert.objects.filter(
        incident__in=incidents,
        detection__stream__agent__in=agents,
        created__range=(start, now),
    )
    has_fixtures = False
    for row in alerts.values(slot=truncate("created")).annotate(
        total=Count("pk"),
        fixtures=Count("pk", filter=Q(incident__stream__source="fixture")),
    ):
        bins[row["slot"].isoformat()[:length]]["alerts"] = row["total"]
        has_fixtures |= bool(row["fixtures"])
    recent = [
        dict(
            id=a.pk,
            created=a.created,
            severity=a.incident.severity,
            agent=a.incident.stream.agent.name,
            source=a.incident.stream.source,
            detector=a.incident.stream.detector,
            incident=a.incident_id,
        )
        for a in alerts.select_related("incident__stream__agent").order_by(
            "-created", "pk"
        )[:5]
    ]
    active = agents.filter(key_digest__isnull=False).aggregate(
        enrolled=Count("pk"),
        recent=Count(
            "pk",
            filter=Q(last_seen__gte=now - timedelta(seconds=135))
            | Q(monitor__interval=300, last_seen__gte=now - timedelta(seconds=615)),
        ),
        never=Count("pk", filter=Q(last_seen__isnull=True)),
    )
    cases = incidents.exclude(status=Incident.Status.RESOLVED).aggregate(
        total=Count("pk"),
        high=Count("pk", filter=Q(severity="high")),
        fixtures=Count("pk", filter=Q(stream__source="fixture")),
    )
    jobs = ScoreJob.objects.filter(stream__agent__in=agents).aggregate(
        pending=Count("pk", filter=Q(state__in=["pending", "running"])),
        failed=Count("pk", filter=Q(state="failed")),
        complete=Count("pk", filter=Q(state="complete")),
        fixtures=Count("pk", filter=Q(stream__source="fixture")),
    )
    return Response(
        dict(
            workspace=workspace,
            period=period,
            as_of=now,
            series=list(bins.values()),
            agents=active,
            incidents=cases,
            recent=recent,
            scoring=jobs,
            champions=Policy.objects.filter(
                workspace_id=workspace, champion__isnull=False
            ).count(),
            includes_fixtures=bool(
                has_fixtures
                or cases["fixtures"]
                or jobs["fixtures"]
                or any(b["fixtures"] for b in bins.values())
                or Demo.objects.filter(workspace_id=workspace).exists()
            ),
        )
    )


@never_cache
@api_view(["GET"])
def audit(request, workspace):
    get_object_or_404(
        request.user.memberships, workspace_id=workspace, role=Membership.Role.ADMIN
    )
    rows = (
        Audit.objects.filter(workspace_id=workspace)
        .select_related("actor")
        .order_by("-at", "-pk")
    )
    return Response(
        dict(
            workspace=workspace,
            **page_data(
                request,
                rows,
                lambda r: dict(
                    id=r.pk,
                    at=r.at,
                    actor=r.actor.name if r.actor else None,
                    action=r.action,
                ),
            ),
        )
    )
