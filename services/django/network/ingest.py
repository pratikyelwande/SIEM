"""Append agent observations under the same lock used by credential revocation."""

import hashlib
import json

from accounts.models import Audit
from agents.auth import AgentKey, locked_agent
from detection.models import ScoreJob, Stream
from detection.queue import IDENTITY
from django.db import transaction
from django.utils import timezone
from rest_framework.decorators import api_view, authentication_classes, throttle_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from telemetry.models import Delivery

from python_agent.network_schema import FAMILIES, validate

from .models import (
    CaptureSession,
    FlowSummary,
    IdentityChangeEvent,
    IdentitySnapshot,
    NetworkInterface,
    RouteHop,
    RouteObservation,
)
from .planning import match


class ObservationThrottle(UserRateThrottle):
    scope = "network"
    rate = "12/min"


def compare(previous, identity):
    first = dict(previous.first_egress) if previous else {}
    last = dict(previous.last_egress) if previous else {}
    changes = []
    incomplete = False
    if previous:
        for key in ("mac", "permanent_mac", "addresses", "gateways", "state"):
            if previous.identity[key] != identity[key]:
                changes.append(key)
                incomplete |= previous.identity[key] in (None, "unknown") or identity[
                    key
                ] in (None, "unknown")
    for key in FAMILIES:
        item = identity[key]
        if item["status"] == "observed":
            first.setdefault(key, item)
            if key in last and last[key]["address"] != item["address"]:
                changes.append(key)
                incomplete |= previous.identity[key]["status"] != "observed"
            last[key] = item
        elif item["status"] == "error":
            incomplete = True
    return first, last, changes, "incomplete" if incomplete else "unexplained"


def record_session(snapshot, data):
    if data["capture"] is not None:
        info = data["capture"].copy()
        rows = info.pop("flows")
        capture = CaptureSession.objects.create(snapshot=snapshot, **info)
        FlowSummary.objects.bulk_create(
            [
                FlowSummary(capture=capture, ordinal=n, metadata=row)
                for n, row in enumerate(rows)
            ]
        )
    if data["route"] is not None:
        info = data["route"].copy()
        hops = info.pop("hops")
        route = RouteObservation.objects.create(snapshot=snapshot, **info)
        RouteHop.objects.bulk_create([RouteHop(route=route, **row) for row in hops])


@api_view(["POST"])
@authentication_classes([AgentKey])
@throttle_classes([UserRateThrottle, ObservationThrottle])
@transaction.atomic
def observe(request):
    try:
        data = request.data
        observed = validate(data)
    except (ValueError, TypeError, OverflowError, RecursionError):
        raise ValidationError("Invalid network observation.") from None
    if data["agent_id"] != str(request.user.pk):
        raise PermissionDenied()
    agent = locked_agent(request)
    digest = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
    key = data["observation_id"]
    prior = Delivery.objects.filter(agent=agent, event_id=key).first()
    if prior:
        if IdentitySnapshot.objects.filter(delivery=prior, digest=digest).exists():
            return Response({"observation_id": key, "duplicate": True})
        return Response({"detail": "Conflicting observation ID."}, status=409)
    interface, _ = NetworkInterface.objects.select_for_update().get_or_create(
        agent=agent, name=data["name"], source=data["source"]
    )
    previous = interface.current
    if previous and previous.observed >= observed:
        return Response(
            {"detail": "Observation must follow the latest snapshot."}, status=409
        )
    first, last, changes, status = compare(previous, data["identity"])
    now = timezone.now()
    doc = dict(
        schema_version="1",
        parser_version="network-v1",
        event_id=key,
        agent_id=str(agent.pk),
        workspace_id=agent.workspace_id,
        source=interface.source,
        observed_at_utc=observed.isoformat(),
        ingested_at_utc=now.isoformat(),
        event_type="network.identity_change" if changes else "network.snapshot",
        severity="warning" if changes else "info",
        message="Network identity changed" if changes else "Network interface observed",
        attributes={
            "interface_id": str(interface.pk),
            "changed": ",".join(changes),
            "status": status if changes else "observed",
        },
    )
    delivery = Delivery.objects.create(agent=agent, event_id=key, document=doc)
    snapshot = IdentitySnapshot.objects.create(
        interface=interface,
        delivery=delivery,
        observed=observed,
        identity=data["identity"],
        first_egress=first,
        last_egress=last,
        digest=digest,
    )
    if not previous:
        interface.original = interface.baseline = snapshot
    interface.current = snapshot
    interface.save()
    if changes:
        change = IdentityChangeEvent.objects.create(
            previous=previous, snapshot=snapshot, fields=changes, status=status
        )
        match(change, interface, observed)
        stream, _ = Stream.objects.get_or_create(
            agent=agent, source=interface.source, detector=IDENTITY
        )
        ScoreJob.objects.create(
            stream=stream,
            last=delivery,
            event_ids=[str(previous.delivery.event_id), key],
            observed=observed,
            version="network-rule-v1",
            feature_version="identity-v1",
        )
    record_session(snapshot, data)
    agent.last_seen = now
    agent.save(update_fields=["last_seen"])
    Audit.objects.create(
        workspace_id=agent.workspace_id,
        target=str(snapshot.pk),
        action=doc["event_type"],
    )
    for kind in ("capture", "route"):
        if data[kind] is not None:
            record = getattr(snapshot, kind)
            Audit.objects.create(
                workspace_id=agent.workspace_id,
                target=str(record.pk),
                action=f"network.{kind}.{record.status}",
            )
    return Response({"observation_id": key, "duplicate": False}, status=202)
