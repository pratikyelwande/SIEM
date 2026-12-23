import re

from accounts.models import Audit
from agents.views import visible
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache
from incidents.models import Incident
from incidents.views import page_data
from rest_framework import serializers
from rest_framework.decorators import api_view, throttle_classes
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from telemetry.serializers import SECRET

from .analysis import analyze, limited
from .library import catalog
from .models import Collection, Investigation


class AnalystThrottle(UserRateThrottle):
    rate = "12/min"
    scope = "investigation"

    def allow_request(self, request, view):
        return request.method == "GET" or super().allow_request(request, view)


class Ask(serializers.Serializer):
    question = serializers.CharField(min_length=5, max_length=240)
    request_id = serializers.UUIDField()
    alert_id = serializers.UUIDField(required=False)

    def validate(self, attrs):
        if self.initial_data.keys() - self.fields.keys():
            raise serializers.ValidationError("Unexpected input.")
        text = attrs["question"]
        # Allow the benchmark phrase without accepting a pasted credential.
        prose = re.sub(r"\bunknown tokens?\b", "unknown signatures", text, flags=re.I)
        if SECRET.search(prose) or re.search(
            r"[@:=/<>\x00-\x1f]|\b\d{1,3}(?:\.\d{1,3}){3}\b|\S{36}", text
        ):
            raise serializers.ValidationError(
                "Omit identifiers, credentials, URLs and commands."
            )
        return attrs


def entry(row, allowed):
    job = row.alert.detection
    report = row.report
    document = report["document"]
    if document:
        key = document["digest"]
        if key not in allowed:
            report = limited("knowledge_revoked")
        else:
            # Expose the original reviewed options as well as the chosen sentences.
            report = {**report, "document": {"digest": key, **allowed[key]}}
    return dict(
        id=row.pk,
        alert_id=row.alert_id,
        incident_id=row.incident_id,
        created=row.created,
        question=row.question,
        event_ids=job.event_ids,
        source=job.stream.source,
        detector=job.stream.detector,
        score=job.score,
        threshold=job.threshold,
        version=job.version,
        **report,
    )


@never_cache
@api_view(["GET", "POST"])
@throttle_classes([UserRateThrottle, AnalystThrottle])
def investigations(request, pk):
    user = request.user
    incident = get_object_or_404(
        Incident.objects.filter(stream__agent__in=visible(user)).select_related(
            "stream__agent"
        ),
        pk=pk,
    )
    if request.method == "POST" and incident.stream.detector not in (
        "auth_failures",
        "transformer",
    ):
        return Response(
            {"detail": "This detector supports the scoped evidence view only."},
            status=400,
        )
    workspace = incident.stream.agent.workspace_id
    collection = Collection.objects.filter(workspace_id=workspace).first()
    allowed = {
        key: section
        for key, section in catalog().items()
        if collection and key in collection.pins
    }
    history = Investigation.objects.filter(
        incident=incident,
        alert__incident=incident,
        alert__detection__stream=incident.stream,
    ).select_related("alert__detection__stream")
    if request.method == "GET":
        return Response(
            page_data(
                request,
                history.order_by("-created", "pk"),
                lambda row: entry(row, allowed),
            )
        )

    def audit(action):
        Audit.objects.create(
            actor=user,
            workspace_id=workspace,
            target=str(pk),
            action="investigation." + action,
        )

    form = Ask(data=request.data)
    if not form.is_valid():
        audit("invalid")
        return Response(form.errors, status=400)
    args = form.validated_data
    key = dict(actor=user, incident=incident, request_id=args["request_id"])

    def replay(row):
        if (
            row.question != args["question"]
            or args.get("alert_id", row.alert_id) != row.alert_id
        ):
            audit("conflict")
            return Response(
                {"detail": "Investigation request ID already used."}, status=409
            )
        return Response(entry(row, allowed))

    existing = history.filter(**key).first()
    if existing:
        return replay(existing)
    alerts = incident.alerts.filter(
        detection__stream=incident.stream, detection__state="complete"
    ).select_related("detection__stream")
    if "alert_id" in args:
        alerts = alerts.filter(pk=args["alert_id"])
    alert = alerts.order_by("-created", "-pk").first()
    if not alert:
        audit("missing_alert")
        return Response({"detail": "Alert unavailable."}, status=404)
    report = analyze(alert.detection, args["question"], collection)
    # External work holds no database locks. Recheck permission and publication
    # before recording or returning a result after slow generation.
    with transaction.atomic():
        get_object_or_404(user.memberships.select_for_update(), workspace_id=workspace)
        current = (
            Collection.objects.select_for_update()
            .filter(workspace_id=workspace)
            .first()
        )
        if (current and current.updated) != (collection and collection.updated):
            audit("snapshot_changed")
            return Response(
                {"detail": "Knowledge changed. Retry the investigation."}, status=409
            )
        row, created = Investigation.objects.get_or_create(
            **key, defaults=dict(alert=alert, question=args["question"], report=report)
        )
        if not created:
            return replay(row)
        audit(report["status"])
        return Response(entry(row, allowed), status=201)
