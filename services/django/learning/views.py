"""Administrative actions and predictions scoped to one workspace and family."""

import math
import time
from datetime import timedelta

from accounts.models import Audit
from detection.scoring import Unavailable, internal
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.cache import never_cache
from incidents.views import Page, page_data
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.response import Response

from ml.triage import FAMILIES, FEATURES, POLICY, PROBE, Skip, decision, load, require

from .data import collect, evidence_for, extract, incidents, reviewed
from .models import (
    Demo,
    DeploymentHistory,
    NormalReview,
    Policy,
    Prediction,
)
from .worker import LIMIT, audit, close, enqueue


def member(request, workspace, family, lock=False):
    if family not in FAMILIES:
        raise Http404
    rows = request.user.memberships
    if lock:
        rows = rows.select_for_update()
    return get_object_or_404(rows, workspace_id=workspace)


def run_data(row):
    model = getattr(row, "model", None)
    drift = getattr(row, "drift", None)
    release = None
    if model:
        ev = model.evaluation
        release = dict(
            version=model.pk,
            verdict=model.verdict,
            card=model.card,
            candidate=ev.candidate,
            champion=ev.champion,
            compared=ev.compared,
            reasons=ev.reasons,
        )
    return dict(
        id=row.pk,
        created=row.created,
        started=row.started,
        finished=row.finished,
        attempts=row.attempts,
        status=row.status,
        reason=row.reason,
        cancel_requested=row.cancelled,
        generation=row.generation,
        scheduled=row.requester_id is None,
        drift=drift.report if drift else None,
        snapshot=row.snapshot_id,
        manifest=row.snapshot.manifest if row.snapshot_id else None,
        model=release,
    )


def deployment(row):
    return dict(
        generation=row.generation,
        action=row.action,
        at=row.at,
        actor=row.actor_id,
        previous=row.previous_id,
        current=row.current_id,
    )


class HistoryPage(Page):
    history_page = serializers.IntegerField(default=1, min_value=1, max_value=10000)


def origin(workspace):
    return (
        "synthetic" if Demo.objects.filter(workspace_id=workspace).exists() else "local"
    )


@never_cache
@api_view(["GET"])
def history(request, workspace, family):
    membership = member(request, workspace, family)
    policy = Policy.objects.filter(workspace_id=workspace, family=family).first()
    form = HistoryPage(data=request.query_params)
    form.is_valid(raise_exception=True)
    offset = (form.validated_data["history_page"] - 1) * 25
    jobs = dict(count=0, results=[])
    changes, checks = [], []
    total = 0
    latest = None
    if policy:
        jobs = page_data(
            request,
            policy.runs.select_related("model__evaluation", "snapshot", "drift"),
            run_data,
            HistoryPage,
        )
        latest = (
            policy.runs.filter(status="completed")
            .values_list("model__digest", flat=True)
            .first()
        )
        total = policy.deployments.count()
        changes = [
            deployment(row)
            for row in policy.deployments.order_by("-generation")[offset : offset + 25]
        ]
        if policy.champion_id:
            checks = [
                dict(
                    at=check.at,
                    score=check.score,
                    latency_ms=check.latency_ms,
                    probe=check.incident_id is None,
                )
                for check in Prediction.objects.filter(
                    version=policy.champion_id
                ).order_by("-at")[:25]
            ]
    return Response(
        dict(
            **jobs,
            workspace=workspace,
            family=family,
            admin=membership.role == "admin",
            source=origin(workspace),
            enabled=policy.enabled if policy else False,
            hours=policy.hours if policy else 0,
            due=policy.due if policy and policy.enabled and policy.hours else None,
            generation=policy.generation if policy else 0,
            active=policy.champion_id if policy else None,
            latest=latest,
            deployments=changes,
            deployment_count=total,
            checks=checks,
            config=POLICY,
        )
    )


class Action(serializers.Serializer):
    action = serializers.ChoiceField(
        choices=[
            "configure",
            "queue",
            "cancel",
            "retry",
            "approve",
            "rollback",
            "curate",
        ]
    )
    enabled = serializers.BooleanField(required=False)
    hours = serializers.IntegerField(min_value=0, max_value=720, required=False)
    run = serializers.UUIDField(required=False)
    incident = serializers.UUIDField(required=False)
    version = serializers.RegexField(r"^[a-f0-9]{64}$", required=False)
    generation = serializers.IntegerField(required=False, min_value=0)
    acknowledge = serializers.BooleanField(required=False)

    def validate(self, attrs):
        fields = {
            "configure": "enabled hours acknowledge",
            "queue": "",
            "cancel": "run",
            "retry": "run",
            "approve": "version generation acknowledge",
            "rollback": "version generation acknowledge",
            "curate": "incident enabled acknowledge",
        }
        if set(self.initial_data) != {"action", *fields[attrs["action"]].split()}:
            raise serializers.ValidationError("Unexpected control fields.")
        for key in ("acknowledge", "enabled", "hours", "generation"):
            if key in attrs and type(self.initial_data[key]) is not type(attrs[key]):
                raise serializers.ValidationError("Invalid control type.")
        if attrs.get("acknowledge", True) is not True:
            raise serializers.ValidationError("Explicit acknowledgement required.")
        return attrs


def predict(model, sample):
    policy = model.run.policy
    result = internal(
        "triage",
        dict(
            version=model.pk,
            features=FEATURES,
            workspace=policy.workspace_id,
            source=origin(policy.workspace_id),
            family=policy.family,
            sample=sample,
        ),
    )
    value = result.get("score") if isinstance(result, dict) else None
    if (
        type(value) not in (int, float)
        or not 0 <= value < 1e12
        or result.get("version") != model.pk
        or result.get("features") != FEATURES
        or result.get("threshold") != model.card["threshold"]
    ):
        raise Unavailable("Incompatible triage result")
    return value


def verify(target, policy, *, rollback=False):
    require(
        target.run.policy_id == policy.pk
        and target.verdict == "passed"
        and (
            target.run.config == POLICY
            or (
                rollback
                and target.run.config == dict(POLICY, version="triage-gates-v1")
            )
        )
    )
    ev = target.evaluation
    require(
        not ev.reasons
        and not decision(ev.candidate, ev.champion, target.card["peak_mb"])
    )
    artifact = load(target.pk)
    require(
        artifact["snapshot"] == target.run.snapshot_id
        and artifact["features"] == FEATURES
        and artifact["source"] == origin(policy.workspace_id)
    )
    # Refuse stale or withdrawn labels, even after evaluation.
    snap = load(target.run.snapshot_id)
    source, rows, _ = collect(policy.workspace_id, policy.family)
    current = {r["key"]: r for r in rows}
    require(
        source == artifact["source"]
        and all(
            current.get(row["key"]) == row
            for part in snap["parts"].values()
            for row in part
        )
    )
    require(
        math.isclose(
            predict(target, PROBE), target.card["probe"], rel_tol=1e-6, abs_tol=1e-7
        )
    )


def switch(policy, data, actor):
    require(policy.generation == data["generation"])
    if data["action"] == "approve":
        require(policy.enabled)
        latest = policy.runs.filter(status="completed").first()
        require(
            latest
            and latest.generation == policy.generation
            and latest.model.pk == data["version"]
        )
        target = latest.model
        require(target.evaluation.compared == (policy.champion_id or ""))
    else:
        require(policy.champion_id == data["version"])
        prior = (
            policy.deployments.filter(current=policy.champion, action="approve")
            .order_by("-generation")
            .first()
        )
        require(prior)
        target = prior.previous
    if target:
        verify(target, policy, rollback=data["action"] == "rollback")
    policy.generation += 1
    item = DeploymentHistory.objects.create(
        policy=policy,
        previous=policy.champion,
        current=target,
        actor=actor,
        generation=policy.generation,
        action=data["action"],
    )
    policy.champion = target
    policy.save(update_fields=["champion", "generation"])
    audit(policy, data["action"], data["version"], actor)
    return Response(deployment(item))


@never_cache
@api_view(["POST"])
@transaction.atomic
def control(request, workspace, family):
    user = request.user
    membership = member(request, workspace, family, True)

    def deny(reason, code=409):
        Audit.objects.create(
            actor=user, workspace_id=workspace, action="training.denied", target=family
        )
        return Response({"detail": reason}, status=code)

    if membership.role != "admin":
        return deny("Administrator required.", 403)
    form = Action(data=request.data)
    if not form.is_valid():
        return deny("Invalid action or missing acknowledgement.", 400)
    values = form.validated_data
    action = values["action"]
    policy, _ = Policy.objects.select_for_update().get_or_create(
        workspace_id=workspace, family=family
    )
    if action == "configure":
        policy.enabled = values["enabled"]
        policy.hours = values["hours"] if policy.enabled else 0
        policy.due = timezone.now() + timedelta(hours=policy.hours)
        policy.save()
        if not policy.enabled:
            for run in policy.runs.select_for_update().filter(
                status__in=["queued", "running"]
            ):
                run.cancelled = True
                run.save(update_fields=["cancelled"])
                if run.status == "queued":
                    close(run, "cancelled", "Training disabled")
        audit(policy, "enabled" if policy.enabled else "disabled", family, user)
        return Response(status=204)
    if action == "curate":
        if family != "autoencoder" or origin(workspace) != "local":
            return deny("Only local autoencoder windows can be curated.")
        incident = get_object_or_404(incidents(workspace), pk=values["incident"])
        if values["enabled"]:
            try:
                row, _ = reviewed(incident, evidence_for([incident]))
                require(not row["y"])
            except (KeyError, TypeError, ValueError):
                return deny("Requires resolved, reviewed false-positive evidence.")
            NormalReview.objects.update_or_create(
                incident=incident, defaults=dict(fingerprint=row["key"], actor=user)
            )
        else:
            NormalReview.objects.filter(incident=incident).delete()
        audit(
            policy, "curated" if values["enabled"] else "withdrawn", incident.pk, user
        )
        return Response(status=204)
    if action in ("approve", "rollback"):
        try:
            return switch(policy, values, user)
        except (KeyError, TypeError, ValueError, OSError, Unavailable, Skip):
            return deny(
                "Release blocked. Check generation, reviews, gates, private service and artifacts."
            )
    if action == "queue":
        job = enqueue(policy, user)
        if job is None:
            return deny("Training disabled or a job is already active.")
    else:
        job = get_object_or_404(policy.runs.select_for_update(), pk=values["run"])
        if action == "cancel":
            if job.status not in ("queued", "running"):
                return deny("Job is no longer active.")
            job.cancelled = True
            job.save(update_fields=["cancelled"])
            if job.status == "queued":
                close(job, "cancelled", "Cancelled before training")
        else:
            if (
                not policy.enabled
                or job.status != "failed"
                or job.attempts >= LIMIT
                or policy.runs.filter(status__in=["queued", "running"]).exists()
            ):
                return deny("Retry unavailable.")
            job.status = "queued"
            job.finished = job.started = None
            job.reason = ""
            job.save()
        audit(policy, action, job.pk, user)
    return Response(dict(id=job.pk, status=job.status), status=202)


class Sample(serializers.Serializer):
    incident = serializers.UUIDField(required=False)

    def validate(self, attrs):
        if set(self.initial_data) != set(attrs):
            raise serializers.ValidationError("Unexpected sample fields.")
        return attrs


@never_cache
@api_view(["POST"])
def score(request, workspace, family):
    member(request, workspace, family)
    policy = Policy.objects.filter(workspace_id=workspace, family=family).first()
    if not policy or not policy.champion_id:
        return Response({"detail": "No approved model."}, status=409)
    form = Sample(data=request.data)
    form.is_valid(raise_exception=True)
    incident = None
    sample = PROBE
    if "incident" in form.validated_data:
        if origin(workspace) != "local":
            return Response(
                {"detail": "Synthetic models cannot score incidents."}, status=409
            )
        incident = get_object_or_404(
            incidents(workspace), pk=form.validated_data["incident"]
        )
        try:
            sample, ids = extract(incident)
            require(len(evidence_for([incident])) == len(ids))
        except (ValueError, TypeError, KeyError):
            return Response({"detail": "Incompatible incident evidence."}, status=409)
    target = policy.champion
    started = time.monotonic()
    value = None
    try:
        value = predict(target, sample)
    except Unavailable:
        return Response({"detail": "Pinned model unavailable."}, status=503)
    finally:
        Prediction.objects.create(
            version=target,
            incident=incident,
            score=value,
            latency_ms=(time.monotonic() - started) * 1000,
        )
        audit(
            policy,
            "scored" if value is not None else "unavailable",
            target.pk,
            request.user,
        )
    return Response(
        dict(
            version=target.pk,
            score=value,
            threshold=target.card["threshold"],
            features=FEATURES,
            probe=not incident,
        )
    )
