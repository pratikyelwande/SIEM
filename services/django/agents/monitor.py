from datetime import timedelta

from accounts.models import Audit, Membership
from detection.models import ScoreJob
from django.db import transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.cache import never_cache
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from telemetry.models import Delivery

from .models import Monitor
from .views import visible


class Settings(serializers.Serializer):
    interval = serializers.ChoiceField(choices=[60, 300])
    cpu = serializers.IntegerField(min_value=1, max_value=99)
    memory = serializers.IntegerField(min_value=1, max_value=99)
    duration = serializers.IntegerField(min_value=1, max_value=60)
    maintenance = serializers.IntegerField(min_value=0, max_value=1440, required=False)


def snapshot(policy, observed):
    return dict(
        interval=policy.interval,
        cpu=policy.cpu,
        memory=policy.memory,
        duration=policy.duration,
        fixture=policy.fixture,
        maintenance=bool(
            policy.maintenance_start
            and policy.maintenance_start <= observed < policy.maintenance_end
        ),
    )


def counts(rows):
    return dict(rows.order_by().values_list("state").annotate(n=Count("pk")))


@never_cache
@api_view(["GET", "POST"])
@transaction.atomic
def monitor(request, pk):
    write = request.method == "POST"
    rows = visible(request.user)
    agent = get_object_or_404(
        rows.select_for_update(of=("self",)) if write else rows, pk=pk
    )
    members = request.user.memberships
    role = get_object_or_404(
        members.select_for_update() if write else members, workspace=agent.workspace
    )
    admin = role.role == Membership.Role.ADMIN
    now = timezone.now()
    policy = getattr(agent, "monitor", None) or Monitor(agent=agent)
    if write:
        if not admin:
            raise PermissionDenied()
        form = Settings(data=request.data)
        form.is_valid(raise_exception=True)
        if set(request.data) - form.fields.keys():
            raise ValidationError("Unexpected settings.")
        data = dict(form.validated_data)
        minutes = data.pop("maintenance", None)
        if minutes is not None:
            policy.maintenance_start = now
            policy.maintenance_end = now + timedelta(minutes=minutes)
        for key, value in data.items():
            setattr(policy, key, value)
        policy.save()
        Audit.objects.create(
            actor=request.user,
            workspace_id=agent.workspace_id,
            action="monitor.configure",
            target=str(agent.pk),
        )
    events = Delivery.objects.filter(agent=agent)
    last = (
        events.order_by("-pk")
        .values_list("document__ingested_at_utc", flat=True)
        .first()
    )
    latest = agent.samples.order_by("-received").first()
    age = (now - agent.last_seen).total_seconds() if agent.last_seen else None
    status = (
        "revoked"
        if not agent.key_digest
        else "never"
        if age is None
        else "offline"
        if age > policy.interval * 5
        else "stale"
        if age > policy.interval * 2 + 15
        else "recent"
    )
    return Response(
        dict(
            admin=admin,
            settings=snapshot(policy, now),
            maintenance_end=policy.maintenance_end,
            contact=status,
            heartbeat=agent.last_seen,
            last_event=last,
            last_sample=latest.received if latest else None,
            endpoint_queue=latest.data.get("delivery") if latest else None,
            queue_observed=latest.observed
            if latest and "delivery" in latest.data
            else None,
            outcome=latest.outcome if latest else None,
            pending_samples=agent.samples.filter(outcome="pending").count(),
            baseline=policy.baseline.get("count", 0)
            if policy.baseline.get("policy") == snapshot(policy, now)
            else 0,
            baseline_version=policy.baseline.get("version"),
            accepted=events.count(),
            index=counts(events),
            scores=counts(ScoreJob.objects.filter(stream__agent=agent)),
        )
    )
