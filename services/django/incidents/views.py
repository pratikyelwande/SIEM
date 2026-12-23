"""All evidence and actions are scoped through the originating agent."""

from accounts.models import Audit, Membership
from agents.views import visible
from detection.models import ScoreJob
from django.db import transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.response import Response
from telemetry.models import Delivery
from telemetry.serializers import SECRET

from .models import Activity, Alert, Incident


class Page(serializers.Serializer):
    page = serializers.IntegerField(min_value=1, max_value=10000, default=1)


class JobPage(Page):
    state = serializers.ChoiceField(choices=ScoreJob.State.choices, required=False)


def page_data(request, rows, render, schema=Page):
    params = schema(data=request.query_params)
    params.is_valid(raise_exception=True)
    args = params.validated_data
    start = (args["page"] - 1) * 25
    if "state" in args:
        rows = rows.filter(state=args["state"])
    return {
        "count": rows.count(),
        "results": [render(item) for item in rows[start : start + 25]],
    }


def origin(stream):
    return dict(
        agent_id=stream.agent_id,
        agent_name=stream.agent.name,
        workspace_id=stream.agent.workspace_id,
        detector=stream.detector,
        source=stream.source,
    )


def job_data(job):
    return dict(
        **origin(job.stream),
        id=job.pk,
        state=job.state,
        attempts=job.attempts,
        observed=job.observed,
        created=job.created,
        error=job.error,
        version=job.version,
        feature_version=job.feature_version,
        scored_at=job.scored_at,
        score_type=job.score_type,
        score=job.score,
        threshold=job.threshold,
        unknown_tokens=job.unknown_tokens,
        rationale=job.rationale,
        event_ids=job.event_ids,
    )


@never_cache
@api_view(["GET"])
def jobs(request):
    rows = ScoreJob.objects.filter(
        stream__agent__in=visible(request.user)
    ).select_related("stream__agent")
    data = page_data(request, rows.order_by("-created", "pk"), job_data, JobPage)
    counts = dict.fromkeys(ScoreJob.State.values, 0)
    counts.update(dict(rows.values_list("state").annotate(total=Count("pk"))))
    return Response({**data, "counts": counts})


def alert_data(row):
    return dict(
        id=row.pk,
        incident_id=row.incident_id,
        created=row.created,
        severity=row.incident.severity,
        job=job_data(row.detection),
    )


def scoped_alerts(user):
    return Alert.objects.filter(
        detection__stream__agent__in=visible(user)
    ).select_related("incident", "detection__stream__agent")


@never_cache
@api_view(["GET"])
def alerts(request):
    return Response(
        page_data(
            request, scoped_alerts(request.user).order_by("-created", "pk"), alert_data
        )
    )


@never_cache
@api_view(["GET"])
def alert(request, pk):
    row = get_object_or_404(scoped_alerts(request.user), pk=pk)
    try:
        evidence = [item.document for item in row.detection.evidence()]
    except Delivery.DoesNotExist:
        return Response({"detail": "Incomplete scoring evidence."}, status=503)
    return Response({**alert_data(row), "evidence": evidence})


def person(user):
    return {"id": user.pk, "name": user.name} if user else None


def incident_data(row):
    return dict(
        **origin(row.stream),
        id=row.pk,
        severity=row.severity,
        bucket=row.bucket,
        status=row.status,
        owner=person(row.owner),
        created=row.created,
        updated=row.updated,
        alert_count=row.alert_count,
    )


def scoped_incidents(user):
    return (
        Incident.objects.filter(stream__agent__in=visible(user))
        .select_related("stream__agent", "owner")
        .annotate(alert_count=Count("alerts"))
    )


@never_cache
@api_view(["GET"])
def incidents(request):
    return Response(
        page_data(
            request,
            scoped_incidents(request.user).order_by("-updated", "pk"),
            incident_data,
        )
    )


def activity_data(item):
    return dict(
        id=item.pk,
        at=item.at,
        actor=person(item.actor),
        action=item.action,
        decision=item.decision,
        note=item.note,
        alert_id=item.alert_id,
    )


@never_cache
@api_view(["GET"])
def incident(request, pk):
    row = get_object_or_404(scoped_incidents(request.user), pk=pk)
    timeline = row.timeline.select_related("actor").order_by("-at", "-pk")
    return Response(
        {**incident_data(row), "timeline": page_data(request, timeline, activity_data)}
    )


class Review(serializers.Serializer):
    request_id = serializers.UUIDField()
    action = serializers.ChoiceField(
        choices=[
            "claim",
            "release",
            "resolve",
            "reopen",
            "feedback",
            "note",
            "raise",
            "lower",
            "dismiss",
        ]
    )
    decision = serializers.ChoiceField(
        choices=Activity.Decision.choices, required=False
    )
    note = serializers.CharField(max_length=500, allow_blank=True, required=False)

    def validate(self, attrs):
        if self.initial_data.keys() - self.fields.keys():
            raise serializers.ValidationError("Unexpected field.")
        if attrs["action"] == "feedback":
            if not attrs.get("decision"):
                raise serializers.ValidationError("Decision required.")
        elif attrs["action"] in ("note", "dismiss", "lower", "raise"):
            if "decision" in attrs or not attrs.get("note"):
                raise serializers.ValidationError(
                    "Provide a case note for this action."
                )
        elif "decision" in attrs or "note" in attrs:
            raise serializers.ValidationError(
                "Only feedback accepts a decision or note."
            )
        if SECRET.search(attrs.get("note", "")):
            attrs["note"] = "[redacted]"
        return attrs


@never_cache
@api_view(["POST"])
@transaction.atomic
def review(request, pk):
    user = request.user
    row = get_object_or_404(
        Incident.objects.filter(stream__agent__in=visible(user))
        .select_related("stream__agent")
        .select_for_update(of=("self",)),
        pk=pk,
    )
    workspace = row.stream.agent.workspace_id
    member = get_object_or_404(
        user.memberships.select_for_update(), workspace_id=workspace
    )

    def audit(outcome):
        Audit.objects.create(
            actor=user,
            workspace_id=workspace,
            action="incident." + outcome,
            target=str(pk),
        )

    form = Review(data=request.data)
    if not form.is_valid():
        audit("invalid")
        return Response(form.errors, status=400)
    data = form.validated_data
    action = data["action"]
    previous = row.timeline.filter(actor=user, request_id=data["request_id"]).first()
    if previous:
        if (previous.action, previous.decision, previous.note) == (
            action,
            data.get("decision", ""),
            data.get("note", ""),
        ):
            return Response(activity_data(previous))
        audit(action + ".conflict")
        return Response({"detail": "Review request ID already used."}, status=409)

    if (
        action != "feedback"
        and row.owner_id not in (None, user.pk)
        and member.role != Membership.Role.ADMIN
    ):
        audit(action + ".denied")
        return Response({"detail": "Another analyst owns this incident."}, status=403)

    if action == "claim" and row.status == "open":
        row.owner = user
        row.status = "investigating"
    elif action == "release" and row.status == "investigating":
        row.owner = None
        row.status = "open"
    elif action == "resolve" and row.status == "investigating":
        row.status = "resolved"
    elif action == "reopen" and row.status == "resolved":
        row.status = "open"
        row.owner = None
    elif action == "dismiss" and row.status != "resolved":
        row.status = "resolved"
    elif action in ("raise", "lower"):
        row.severity = "high" if action == "raise" else "medium"
    elif action not in ("feedback", "note"):
        audit(action + ".conflict")
        return Response(
            {"detail": "Incident status changed. Refresh and try again."}, status=409
        )

    row.save()
    item = Activity.objects.create(actor=user, incident=row, **data)
    audit(action)
    return Response(activity_data(item))
