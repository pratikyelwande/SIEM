"""One fixed isolated profile. Agents can report local decisions, never fetch commands."""

from datetime import timedelta

from accounts.models import Audit
from agents.auth import AgentKey, locked_agent
from agents.views import visible
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.cache import never_cache
from incidents.views import page_data
from rest_framework import serializers
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from python_agent.lab_schema import (
    ACTIVE,
    BACKENDS,
    INTERFACE,
    ORIGINAL,
    PROFILE,
    PROPOSED,
    bounds,
    outcome,
)

from .models import NetworkChangeRequest as Change
from .models import NetworkChangeRun as Run


def audit(agent, key, action, actor=None):
    Audit.objects.create(
        workspace_id=agent.workspace_id,
        actor=actor,
        target=str(key),
        action="lab." + action,
    )


def denied(agent, key, action, actor=None, status=409):
    audit(agent, key, action, actor)
    return Response(
        {"detail": action.replace("_", " ").capitalize() + "."}, status=status
    )


def effective(row, now):
    if row.expires <= now:
        if row.status in ("requested", "approved"):
            return "expired"
        if row.status in ("running", "cancel_requested"):
            return "restore_required"
    return row.status


def expire(row, now):
    state = effective(row, now)
    if state != row.status:
        row.status = state
        if state == "expired":
            row.finished = now
        else:
            row.runs.filter(status="running").update(
                status="restore_required", rollback="unverified"
            )
        row.save()
        audit(row.agent, row.pk, state)


def plan(row):
    return dict(
        request_id=row.pk,
        agent_id=row.agent_id,
        interface=row.interface,
        backend=row.backend,
        profile=row.profile,
        original=row.original,
        proposed=row.proposed,
        cycles=row.cycles,
        interval_seconds=row.interval_seconds,
        expires=row.expires,
        status=effective(row, timezone.now()),
    )


def display(row, admin):
    data = plan(row)
    runs = []
    for run in row.runs.all():
        late = data["status"] == "restore_required" and not run.finished
        result = run.result
        if result and not admin:
            result = {**result, "before": None, "observed": None, "after": None}
        runs.append(
            dict(
                number=run.number,
                started=run.started,
                finished=run.finished,
                result=result,
                rollback="unverified" if late else run.rollback,
                status="restore_required" if late else run.status,
            )
        )
    if not admin:
        data.update(original=None, proposed=None)
    return dict(
        **data,
        created=row.created,
        approved=row.approved,
        finished=row.finished,
        cancelled=row.cancelled,
        requester=row.requester_id if admin else None,
        operator=row.operator if admin else "",
        cancelled_by=row.cancelled_by_id if admin else None,
        runs=runs,
    )


class Proposal(serializers.Serializer):
    request_id = serializers.UUIDField()
    backend = serializers.ChoiceField(choices=BACKENDS)
    cycles = serializers.IntegerField(default=1)
    interval_seconds = serializers.IntegerField(default=5)
    acknowledge = serializers.BooleanField()

    def validate(self, attrs):
        try:
            if (
                self.initial_data.keys() - self.fields.keys()
                or self.initial_data["acknowledge"] is not True
            ):
                raise ValueError
            bounds(
                attrs["backend"],
                self.initial_data.get("cycles", 1),
                self.initial_data.get("interval_seconds", 5),
            )
        except (ValueError, TypeError):
            raise serializers.ValidationError(
                "Check acknowledgment and finite test bounds."
            ) from None
        return attrs


def member_admin(request, agent):
    return (
        request.user.memberships.select_for_update()
        .filter(workspace_id=agent.workspace_id, role="admin")
        .exists()
    )


@never_cache
@api_view(["GET", "POST"])
@transaction.atomic
def changes(request, pk):
    if request.method == "GET":
        agent = get_object_or_404(visible(request.user), pk=pk)
        admin = request.user.memberships.filter(
            workspace_id=agent.workspace_id, role="admin"
        ).exists()
        rows = (
            Change.objects.filter(agent=agent)
            .prefetch_related("runs")
            .order_by("-created", "pk")
        )
        return Response(
            dict(
                **page_data(request, rows, lambda row: display(row, admin)),
                admin=admin,
                active=bool(agent.key_digest),
                name=agent.name,
                original=ORIGINAL if admin else None,
                proposed=PROPOSED if admin else None,
            )
        )
    agent = get_object_or_404(
        visible(request.user).select_for_update(of=("self",)), pk=pk
    )
    if not member_admin(request, agent):
        return denied(agent, pk, "admin_required", request.user, 403)
    form = Proposal(data=request.data)
    if not form.is_valid():
        return denied(agent, pk, "invalid_proposal", request.user, 400)
    values = form.validated_data
    key = values.pop("request_id")
    values.pop("acknowledge")
    now = timezone.now()
    for row in Change.objects.select_for_update().filter(
        agent=agent, status__in=ACTIVE
    ):
        expire(row, now)
    prior = Change.objects.filter(agent=agent, pk=key).first()
    if prior:
        if prior.requester_id == request.user.pk and all(
            getattr(prior, k) == v for k, v in values.items()
        ):
            return Response(display(prior, True))
        return denied(agent, pk, "request_conflict", request.user)
    if not agent.key_digest:
        return denied(agent, pk, "credential_revoked", request.user)
    if Change.objects.filter(agent=agent, status__in=ACTIVE).exists():
        return denied(agent, pk, "interface_locked", request.user)
    try:
        with transaction.atomic():
            row = Change.objects.create(
                id=key,
                agent=agent,
                requester=request.user,
                expires=now + timedelta(minutes=15),
                interface=INTERFACE,
                profile=PROFILE,
                original=ORIGINAL,
                proposed=PROPOSED,
                **values,
            )
    except IntegrityError:
        return denied(agent, pk, "request_conflict", request.user)
    audit(agent, key, "requested", request.user)
    return Response(display(row, True), status=201)


@never_cache
@api_view(["POST"])
@transaction.atomic
def cancel(request, pk):
    # Serialize proposals, cancellation and local decisions in agent-first order.
    agent = get_object_or_404(
        visible(request.user).select_for_update(of=("self",)),
        networkchangerequest__pk=pk,
    )
    if not member_admin(request, agent):
        return denied(agent, pk, "admin_required", request.user, 403)
    row = get_object_or_404(Change.objects.select_for_update(), agent=agent, pk=pk)
    if request.data != {}:
        return denied(row.agent, pk, "invalid_cancel", request.user, 400)
    now = timezone.now()
    expire(row, now)
    if row.status in ("requested", "approved", "running"):
        row.status = "cancel_requested" if row.status == "running" else "cancelled"
        row.cancelled = now
        row.cancelled_by = request.user
        if row.status == "cancelled":
            row.finished = now
        row.save()
        audit(row.agent, pk, row.status, request.user)
    elif not row.cancelled:
        return denied(row.agent, pk, "already_closed_or_frozen", request.user)
    return Response(display(row, True))


class Decision(serializers.Serializer):
    action = serializers.ChoiceField(
        choices=["inspect", "approve", "start", "abandon", "finish"]
    )
    approval_id = serializers.UUIDField(required=False)
    operator = serializers.RegexField(r"\Auid:[0-9]{1,10}\Z", required=False)
    receipt = serializers.UUIDField(required=False)
    number = serializers.IntegerField(min_value=1, max_value=3, required=False)
    result = serializers.JSONField(required=False)

    def validate(self, attrs):
        keys = {
            "inspect": "",
            "approve": "approval_id operator",
            "start": "approval_id receipt number",
            "abandon": "approval_id receipt number",
            "finish": "approval_id receipt number result",
        }[attrs["action"]]
        if set(self.initial_data) != {"action", *keys.split()}:
            raise serializers.ValidationError("Unexpected decision fields.")
        if "number" in attrs and type(self.initial_data["number"]) is not int:
            raise serializers.ValidationError("Cycle number must be an integer.")
        if "result" in attrs:
            try:
                outcome(attrs["result"])
            except (ValueError, TypeError):
                raise serializers.ValidationError("Invalid test readings.") from None
        return attrs


@never_cache
@api_view(["POST"])
@authentication_classes([AgentKey])
@transaction.atomic
def local(request, pk):
    agent = locked_agent(request)
    row = get_object_or_404(Change.objects.select_for_update(), agent=agent, pk=pk)
    form = Decision(data=request.data)
    if not form.is_valid():
        return denied(agent, pk, "invalid_receipt", status=400)
    data = form.validated_data
    now = timezone.now()
    expire(row, now)
    action = data["action"]
    if action == "inspect":
        audit(agent, pk, "dry_run")
        return Response(plan(row))
    if action == "approve":
        if row.status == "requested":
            row.approved = now
            row.operator = data["operator"]
            row.approval_id = data["approval_id"]
            row.status = "approved"
            row.save()
            audit(agent, pk, "approved")
        if row.approval_id != data["approval_id"] or row.operator != data["operator"]:
            return denied(agent, pk, "approval_unavailable")
        return Response(plan(row))
    if row.approval_id != data["approval_id"]:
        return denied(agent, pk, "local_approval_required", status=403)
    if action == "start":
        return begin(row, data, now)
    if action == "abandon":
        # Only a journal entry written before start acknowledgement can take
        # this path. Close an unstarted request even if its start arrives later.
        if not row.runs.filter(number=data["number"]).exists():
            if row.status == "approved" and data["number"] == row.runs.count() + 1:
                row.status = "failed"
                row.finished = now
                row.save()
                audit(agent, pk, "start_abandoned")
            elif row.status not in ("failed", "cancelled", "expired"):
                return denied(agent, pk, "cycle_conflict")
            return Response(plan(row))
        data["result"] = dict(
            before=None, observed=None, after=None, error="preflight", elapsed_ms=0
        )
    return finish(row, data, now)


def begin(row, data, now):
    last = row.runs.order_by("-number").first()
    if (
        last
        and last.receipt == data["receipt"]
        and last.number == data["number"]
        and row.status == "running"
    ):
        return Response(plan(row))
    if (
        row.status != "approved"
        or data["number"] != (last.number + 1 if last else 1)
        or data["number"] > row.cycles
    ):
        return denied(row.agent, row.pk, "cycle_unavailable")
    if last and (
        last.status != "restored"
        or now < last.finished + timedelta(seconds=row.interval_seconds)
    ):
        return denied(row.agent, row.pk, "interval_or_restore_required")
    if (
        not row.agent.workspace.membership_set.select_for_update()
        .filter(user=row.requester, role="admin")
        .exists()
    ):
        row.status = "cancelled"
        row.finished = row.cancelled = now
        row.save()
        return denied(row.agent, row.pk, "requester_access_changed")
    try:
        with transaction.atomic():
            Run.objects.create(
                request=row, number=data["number"], receipt=data["receipt"]
            )
    except IntegrityError:
        return denied(row.agent, row.pk, "cycle_conflict")
    row.status = "running"
    row.save()
    audit(row.agent, row.pk, "cycle_started")
    return Response(plan(row))


def finish(row, data, now):
    run = get_object_or_404(row.runs, receipt=data["receipt"], number=data["number"])
    if run.finished:
        if run.result != data["result"]:
            return denied(row.agent, row.pk, "receipt_conflict")
        return Response(plan(row))
    if row.status not in ("running", "cancel_requested", "restore_required"):
        return denied(row.agent, row.pk, "no_running_cycle")
    run.result = data["result"]
    run.status, run.rollback = outcome(run.result)
    run.finished = now
    run.save()
    row.status = run.status
    if run.status == "restored":
        if row.cancelled:
            row.status = "cancelled"
        elif now >= row.expires:
            row.status = "expired"
        elif run.number < row.cycles:
            row.status = "approved"
    if row.status != "approved":
        row.finished = now
    row.save()
    audit(row.agent, row.pk, "cycle_" + run.status)
    if row.status != run.status:
        audit(row.agent, row.pk, row.status)
    return Response(plan(row))
