"""Planned context and finite, locally approved inventory or simulation runs."""

import re
from datetime import timedelta
from ipaddress import ip_interface, ip_network

from accounts.models import Audit, Membership
from agents.auth import AgentKey, locked_agent
from django.db import transaction
from django.db.models import OuterRef, Subquery
from django.db.models.fields.json import KeyTextTransform
from django.db.models.functions import Greatest
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.cache import never_cache
from incidents.views import page_data
from rest_framework import serializers
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from python_agent.lab_schema import outcome
from python_agent.network_schema import MAC

from .models import (
    IdentitySnapshot,
    MaintenanceWindow,
    NetworkInterface,
    Occurrence,
    Schedule,
)
from .reports import args, audit, membership

GRACE = timedelta(seconds=30)
TIMEOUT = timedelta(seconds=90)


class Window(serializers.Serializer):
    interface = serializers.UUIDField()
    kind = serializers.ChoiceField(choices=["ip", "mac"])
    start = serializers.DateTimeField()
    end = serializers.DateTimeField()
    reason = serializers.CharField(max_length=250)
    requested = serializers.CharField(max_length=64, required=False, allow_blank=True)

    def validate(self, data):
        requested = data.get("requested")
        if not requested:
            return data
        if data["kind"] == "mac":
            value = requested.lower().replace("-", ":")
            if (
                not re.fullmatch(MAC, value)
                or int(value[:2], 16) & 1
                or value == "00:00:00:00:00:00"
            ):
                raise ValidationError("Enter a unicast MAC address.")
        else:
            try:
                address = ip_interface(requested)
                if (
                    "%" in requested
                    or "/" not in requested
                    or not any(
                        address.ip in ip_network(n)
                        for n in [
                            "10.0.0.0/8",
                            "192.168.0.0/16",
                            "172.16.0.0/12",
                            "fc00::/7",
                        ]
                    )
                ):
                    raise ValueError
                value = str(address)
            except ValueError:
                raise ValidationError(
                    "Enter a private LAN address with prefix."
                ) from None
        data["requested"] = value
        return data


class Proposal(serializers.Serializer):
    id = serializers.UUIDField()
    interface = serializers.UUIDField()
    kind = serializers.ChoiceField(choices=["inventory", "simulation"])
    start = serializers.DateTimeField()
    count = serializers.IntegerField(min_value=1, max_value=24)
    interval = serializers.IntegerField(min_value=120, max_value=86400)


def interface(workspace, data):
    return get_object_or_404(
        NetworkInterface.objects.select_for_update(of=("self",)).select_related(
            "agent"
        ),
        pk=data.pop("interface"),
        agent__workspace_id=workspace,
    )


def reviewed_windows(rows, now):
    """Read the actual link, never the isolated simulator profile or a different machine."""
    opening = Greatest(OuterRef("start"), OuterRef("created"))
    snapshots = (
        IdentitySnapshot.objects.filter(
            interface_id=OuterRef("interface_id"), observed__lte=now
        )
        .annotate(mac_value=KeyTextTransform("mac", "identity"))
        .order_by("-observed")
    )
    before = snapshots.filter(observed__lt=opening)
    during = snapshots.filter(observed__gte=opening, observed__lt=OuterRef("end"))
    matched = during.filter(
        change__windows=OuterRef("pk"), mac_value=OuterRef("requested")
    )
    return rows.annotate(
        previous_mac=Subquery(before.values("mac_value")[:1]),
        previous_at=Subquery(before.values("observed")[:1]),
        observed_mac=Subquery(during.values("mac_value")[:1]),
        observed_at=Subquery(during.values("observed")[:1]),
        matched_at=Subquery(matched.values("observed")[:1]),
    )


def window_data(w, admin):
    return dict(
        id=w.pk,
        interface=w.interface_id,
        kind=w.kind,
        start=w.start,
        end=w.end,
        owner=w.owner_id if admin else None,
        reason=w.reason if admin else None,
        requested=w.requested if admin else None,
        readings=dict(
            previous=w.previous_mac,
            previous_at=w.previous_at,
            latest=w.observed_mac,
            latest_at=w.observed_at,
            matched_at=w.matched_at,
        )
        if admin and w.kind == "mac" and hasattr(w, "matched_at")
        else None,
    )


@never_cache
@api_view(["GET", "POST"])
@transaction.atomic
def windows(request, workspace):
    admin = membership(request, workspace, request.method == "POST")
    if request.method == "GET":
        rows = MaintenanceWindow.objects.filter(
            interface__agent__workspace_id=workspace
        ).order_by("-start", "pk")
        if "interface" in request.query_params:
            key = serializers.UUIDField().run_validation(
                request.query_params["interface"]
            )
            rows = rows.filter(interface_id=key)
        if admin:
            rows = reviewed_windows(rows, timezone.now())
        return Response(page_data(request, rows, lambda w: window_data(w, admin)))
    data = args(Window, request.data)
    i = interface(workspace, data)
    if (
        data["kind"] == "mac"
        and data.get("requested")
        and i.current
        and data["requested"] == i.current.identity.get("mac")
    ):
        raise ValidationError(
            "This is already the last observed MAC. Choose a different requested value."
        )
    if data["end"] <= max(timezone.now(), data["start"]):
        raise ValidationError("End must be in the future and after the start.")
    if MaintenanceWindow.objects.filter(
        interface=i, kind=data["kind"], start__lt=data["end"], end__gt=data["start"]
    ).exists():
        return Response({"detail": "Overlapping change window."}, status=409)
    w = MaintenanceWindow.objects.create(interface=i, owner=request.user, **data)
    audit(request, workspace, "window.created", w.pk)
    return Response(window_data(w, True), status=201)


def match(change, i, observed):
    kinds = [k for k, f in (("ip", "addresses"), ("mac", "mac")) if f in change.fields]
    if not kinds:
        return
    matched = list(
        MaintenanceWindow.objects.filter(
            interface=i,
            kind__in=kinds,
            created__lte=observed,
            start__lte=observed,
            end__gt=observed,
        )
    )
    observed_values = change.snapshot.identity
    matched = [
        w
        for w in matched
        if not w.requested
        or (w.kind == "mac" and w.requested == observed_values["mac"])
        or (
            w.kind == "ip"
            and w.requested in observed_values["addresses"]
            and w.requested not in change.previous.identity["addresses"]
        )
    ]
    if matched:
        change.windows.add(*matched)
        Audit.objects.create(
            workspace_id=i.agent.workspace_id,
            target=str(change.snapshot_id),
            action="network.window.match",
        )


def plan(s):
    i = s.interface
    return dict(
        id=str(s.pk),
        agent=str(i.agent_id),
        interface=str(i.pk),
        name=i.name,
        source=i.source,
        kind=s.kind,
        start=s.start.isoformat(),
        count=s.count,
        interval=s.interval,
    )


def effective(r, now):
    if r.status == "pending" and now >= r.due + GRACE:
        return "missed"
    if r.status == "running" and now >= r.started + TIMEOUT:
        return "unverified"
    return r.status


def describe(s, admin):
    now = timezone.now()
    runs = []
    for r in s.runs.all():
        state = effective(r, now)
        runs.append(
            dict(
                id=r.pk,
                due=r.due,
                started=r.started,
                finished=r.finished,
                status=state,
                event=r.reading.delivery.event_id if r.reading_id else None,
                result=r.result if admin else None,
                rollback="unverified"
                if state == "unverified" and s.kind == "simulation"
                else r.rollback,
            )
        )
    return dict(
        **plan(s),
        owner=s.owner_id if admin else None,
        operator=s.operator if admin else None,
        approved=s.approved,
        cancelled=s.cancelled,
        runs=runs,
    )


@never_cache
@api_view(["GET", "POST"])
@transaction.atomic
def schedules(request, workspace):
    admin = membership(request, workspace, request.method == "POST")
    rows = (
        Schedule.objects.filter(interface__agent__workspace_id=workspace)
        .select_related("interface")
        .prefetch_related("runs__reading__delivery")
        .order_by("-created")
    )
    if request.method == "GET":
        return Response(page_data(request, rows, lambda s: describe(s, admin)))
    data = args(Proposal, request.data)
    i = interface(workspace, data)
    existing = rows.filter(pk=data["id"]).first()
    if (
        existing
        and existing.interface == i
        and existing.owner == request.user
        and all(getattr(existing, k) == v for k, v in data.items())
    ):
        return Response(describe(existing, True))
    if Schedule.objects.filter(pk=data["id"]).exists():
        return Response({"detail": "Schedule ID conflict."}, status=409)
    if data["start"] <= timezone.now() or not i.agent.key_digest:
        raise ValidationError("Select an active enrollment and a future start.")
    s = Schedule.objects.create(interface=i, owner=request.user, **data)
    Occurrence.objects.bulk_create(
        [
            Occurrence(schedule=s, due=s.start + timedelta(seconds=n * s.interval))
            for n in range(s.count)
        ]
    )
    audit(request, workspace, "schedule.created", s.pk)
    return Response(describe(s, True), status=201)


def expire(s, now):
    for r in s.runs.filter(status__in=["running", "pending"]):
        state = effective(r, now)
        if state != r.status:
            r.finished = now
            r.status = state
            r.save()
            Audit.objects.create(
                workspace_id=s.interface.agent.workspace_id,
                target=str(r.pk),
                action="network.run." + state,
            )


@api_view(["POST"])
@transaction.atomic
def cancel(request, workspace, pk):
    membership(request, workspace, True)
    s = get_object_or_404(
        Schedule.objects.select_for_update(of=("self",)),
        pk=pk,
        interface__agent__workspace_id=workspace,
    )
    if not s.cancelled:
        s.cancelled = timezone.now()
        expire(s, s.cancelled)
        s.save(update_fields=["cancelled"])
        s.runs.filter(status="pending").update(status="cancelled", finished=s.cancelled)
        audit(request, workspace, "schedule.cancelled", pk)
    return Response(describe(s, True))


def receipt(s, r, data, now):
    if r.status not in ("running", "unverified"):
        if r.status in ("complete", "failed") and data == r.result:
            return
        raise ValidationError("Run has no active claim.")
    if data == {"failed": True}:
        r.status = "failed"
        r.rollback = "unverified" if s.kind == "simulation" else ""
    elif s.kind == "simulation":
        try:
            status, rollback = outcome(data)
        except (ValueError, TypeError, KeyError):
            raise ValidationError("Invalid simulation evidence.") from None
        r.status = "complete" if status == "restored" else "failed"
        r.rollback = (
            "failed"
            if data["after"] is not None and data["before"] != data["after"]
            else ("unverified" if rollback == "not_started" else rollback)
        )
    else:
        if not isinstance(data, dict) or set(data) != {"event"}:
            raise ValidationError("Expected a snapshot receipt.")
        event = serializers.UUIDField().run_validation(data["event"])
        query = s.interface.history.filter(delivery__event_id=event)
        if s.interface.source != "fixture":
            query = query.filter(
                delivery__event_id=r.pk,
                capture__isnull=True,
                route__isnull=True,
                identity__ipv4__status="disabled",
                identity__ipv6__status="disabled",
            )
        r.reading = get_object_or_404(query)
        r.status = "complete"
    r.result = data
    r.finished = now
    r.save()
    Audit.objects.create(
        workspace_id=s.interface.agent.workspace_id,
        target=str(r.pk),
        action="network.run." + r.status,
    )


@never_cache
@api_view(["POST"])
@authentication_classes([AgentKey])
@transaction.atomic
def local(request, pk):
    agent = locked_agent(request)
    s = get_object_or_404(
        Schedule.objects.select_for_update(of=("self",)).select_related(
            "interface__agent"
        ),
        pk=pk,
        interface__agent=agent,
    )
    now = timezone.now()
    expire(s, now)
    body = request.data
    if not isinstance(body, dict):
        raise ValidationError()
    action = body.get("action")
    if body == {"action": "preview"}:
        return Response(plan(s))
    auth = serializers.UUIDField().run_validation(body.get("approval"))
    if (
        action == "finish"
        and set(body) == {"action", "approval", "run", "result"}
        and auth == s.approval
    ):
        r = get_object_or_404(
            s.runs, pk=serializers.UUIDField().run_validation(body["run"])
        )
        receipt(s, r, body["result"], now)
        return Response({"received": r.pk})
    if s.cancelled or not s.runs.filter(status="pending").exists():
        return Response({"done": True})
    if not Membership.objects.filter(
        workspace_id=agent.workspace_id, user_id=s.owner_id, role="admin"
    ).exists():
        raise PermissionDenied()
    if (
        action == "approve"
        and set(body) == {"action", "approval", "operator", "plan"}
        and body["plan"] == plan(s)
    ):
        uid = serializers.RegexField(r"^uid:[0-9]{1,16}$").run_validation(
            body["operator"]
        )
        if s.approval and (auth != s.approval or uid != s.operator):
            raise PermissionDenied()
        if not s.approved:
            s.approval = auth
            s.approved = now
            s.operator = uid
            s.save()
            Audit.objects.create(
                workspace_id=agent.workspace_id,
                action="network.schedule.approved",
                target=str(s.pk),
            )
        return Response({"approved": auth})
    if (
        action != "claim"
        or auth != s.approval
        or set(body) != {"action", "approval", "plan"}
        or body["plan"] != plan(s)
    ):
        raise PermissionDenied()
    r = s.runs.filter(status="pending", due__lte=now).first()
    if not r:
        return Response({"wait": True})
    r.started = now
    r.status = "running"
    r.save()
    Audit.objects.create(
        workspace_id=agent.workspace_id, action="network.run.started", target=str(r.pk)
    )
    return Response(
        dict(
            run=r.pk,
            due=r.due,
            fixture_event=s.interface.current.delivery.event_id
            if s.interface.source == "fixture"
            else None,
        )
    )
