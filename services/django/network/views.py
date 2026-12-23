from ipaddress import ip_interface, ip_network

from accounts.models import Audit, Membership
from agents.views import visible
from django.db import IntegrityError, transaction
from django.db.models import OuterRef, Subquery
from django.db.models.fields.json import KeyTextTransform
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache
from incidents.views import Page, page_data
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.response import Response
from telemetry.search import Unavailable

from python_agent.network_schema import FAMILIES, PROTOCOLS

from .models import (
    BaselineSelection,
    CaptureSession,
    IdentitySnapshot,
    NetworkInterface,
)
from .planning import window_data
from .search import retrieve


def scope(user):
    return NetworkInterface.objects.filter(agent__in=visible(user)).select_related(
        "agent"
    )


def admin(user, workspace_id):
    return user.memberships.filter(
        workspace_id=workspace_id, role=Membership.Role.ADMIN
    ).exists()


def masked(value, allowed):
    return value if allowed or value is None else "masked"


def egress(items, allowed):
    return {
        key: dict(item, address=masked(item["address"], allowed))
        for key, item in items.items()
    }


PRIVATE = tuple(
    map(ip_network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7"))
)


def local_addresses(identity, allowed):
    for i, addr in enumerate(identity["addresses"]):
        ip = ip_interface(addr).ip
        yield dict(
            family=f"IPv{ip.version}",
            value=masked(addr, allowed),
            private=any(ip in n for n in PRIVATE),
            scope=identity["scopes"][i] if "scopes" in identity else "unknown",
        )


def snapshot(row, allowed):
    identity = row.identity
    vpn = identity.get("vpn")
    return dict(
        vpn=dict(
            state=vpn["state"], addresses=[masked(a, allowed) for a in vpn["addresses"]]
        )
        if vpn
        else None,
        id=row.pk,
        observed=row.observed,
        state=identity["state"],
        ipv4_mode=identity.get("ipv4_mode", "unknown"),
        mac=masked(identity["mac"], allowed),
        permanent_mac=masked(identity["permanent_mac"], allowed),
        addresses=list(local_addresses(identity, allowed)),
        ipv6_mode=identity.get("ipv6_mode", "unknown"),
        gateways=[masked(addr, allowed) for addr in identity["gateways"]],
        public=egress({key: identity[key] for key in FAMILIES}, allowed),
        first=egress(row.first_egress, allowed),
        last=egress(row.last_egress, allowed),
    )


class Inventory(Page):
    workspace_id = serializers.IntegerField(min_value=1, required=False)
    agent_id = serializers.UUIDField(required=False)
    interface_id = serializers.UUIDField(required=False)


def vpn_transition(row, allowed):
    """Pair current VPN status with the most recent differing approved VPN reading."""
    current = row.current
    vpn = current.identity.get("vpn") if current else None
    if not vpn:
        return None
    prior = None
    for item in row.history.filter(
        observed__lt=current.observed, identity__has_key="vpn"
    ).order_by("-observed")[:50]:
        prev_vpn = item.identity.get("vpn")
        if prev_vpn and prev_vpn["state"] != vpn["state"]:
            prior = item
            break
    if not prior:
        return None
    prev_vpn = prior.identity["vpn"]
    return dict(
        before_observed=prior.observed,
        before_state=prev_vpn["state"],
        before_addresses=[masked(a, allowed) for a in prev_vpn["addresses"]],
        before_public=egress({k: prior.identity[k] for k in FAMILIES}, allowed),
        after_observed=current.observed,
        after_state=vpn["state"],
        after_addresses=[masked(a, allowed) for a in vpn["addresses"]],
        after_public=egress({k: current.identity[k] for k in FAMILIES}, allowed),
    )


def render_interface(row, admins):
    allowed = row.agent.workspace_id in admins
    return dict(
        id=row.pk,
        agent_id=row.agent_id,
        agent_name=row.agent.name,
        workspace_id=row.agent.workspace_id,
        name=row.name,
        source=row.source,
        can_manage=allowed,
        first_mac=masked(row.first_mac, allowed),
        vpn_transition=vpn_transition(row, allowed),
        original=snapshot(row.original, allowed),
        baseline=snapshot(row.baseline, allowed),
        current=snapshot(row.current, allowed),
    )


@never_cache
@api_view(["GET"])
def inventory(request):
    params = Inventory(data=request.query_params)
    params.is_valid(raise_exception=True)
    filters = dict(params.validated_data)
    filters.pop("page")
    if "workspace_id" in filters:
        filters["agent__workspace_id"] = filters.pop("workspace_id")
    if "interface_id" in filters:
        filters["pk"] = filters.pop("interface_id")
    first_known = (
        IdentitySnapshot.objects.filter(interface_id=OuterRef("pk"))
        .annotate(value=KeyTextTransform("mac", "identity"))
        .filter(value__isnull=False)
        .order_by("observed")
    )
    rows = (
        scope(request.user)
        .annotate(first_mac=Subquery(first_known.values("value")[:1]))
        .filter(**filters)
        .select_related("original", "baseline", "current")
        .order_by("-current__observed", "pk")
    )
    admins = set(
        request.user.memberships.filter(role=Membership.Role.ADMIN).values_list(
            "workspace_id", flat=True
        )
    )

    return Response(page_data(request, rows, lambda row: render_interface(row, admins)))


def observation(row, allowed):
    change = getattr(row, "change", None)
    selection = getattr(row, "selection", None)
    capture = getattr(row, "capture", None)
    route = getattr(row, "route", None)
    return dict(
        event_id=row.delivery.event_id,
        delivery=row.delivery.state,
        snapshot=snapshot(row, allowed),
        change=None
        if not change
        else dict(
            previous=snapshot(change.previous, allowed),
            fields=change.fields,
            windows=[window_data(w, allowed) for w in change.windows.all()],
            status=change.status,
            cause=change.cause,
            actor=change.actor_id if allowed else None,
            job=change.job if allowed else None,
            restoration=change.restoration,
        ),
        selection=None
        if not selection
        else dict(
            at=selection.at,
            actor=selection.actor_id if allowed else None,
            previous=selection.previous_id,
        ),
        capture=None
        if not capture
        else dict(
            id=capture.pk,
            started=capture.started,
            ended=capture.ended,
            status=capture.status,
            dropped=capture.dropped,
        ),
        route=None
        if not route
        else dict(
            id=route.pk,
            at=route.at,
            destination=masked(route.destination, allowed),
            status=route.status,
            hops=[
                dict(ttl=h.ttl, address=masked(h.address, allowed), rtt_ms=h.rtt_ms)
                for h in route.hops.all()
            ],
        ),
    )


@never_cache
@api_view(["GET"])
def history(request, pk):
    interface = get_object_or_404(scope(request.user), pk=pk)
    allowed = admin(request.user, interface.agent.workspace_id)
    rows = (
        interface.history.select_related(
            "change__previous", "selection", "capture", "route", "delivery"
        )
        .prefetch_related("route__hops", "change__windows")
        .order_by("-observed")
    )
    if "event_id" in request.query_params:
        key = serializers.UUIDField().run_validation(request.query_params["event_id"])
        rows = rows.filter(delivery__event_id=key)
    return Response(page_data(request, rows, lambda x: observation(x, allowed)))


class Select(serializers.Serializer):
    snapshot_id = serializers.UUIDField()
    request_id = serializers.UUIDField()


@never_cache
@api_view(["POST"])
@transaction.atomic
def baseline(request, pk):
    interface = get_object_or_404(
        scope(request.user).select_for_update(of=("self",)), pk=pk
    )
    workspace = interface.agent.workspace_id
    member = get_object_or_404(
        request.user.memberships.select_for_update(), workspace_id=workspace
    )

    def audit(action):
        Audit.objects.create(
            actor=request.user,
            workspace_id=workspace,
            target=str(pk),
            action="network.baseline." + action,
        )

    if member.role != Membership.Role.ADMIN:
        audit("denied")
        return Response({"detail": "Workspace administrator required."}, status=403)
    form = Select(data=request.data)
    if not form.is_valid() or set(request.data) != set(form.fields):
        audit("invalid")
        return Response({"detail": "Expected request and snapshot IDs."}, status=400)
    values = form.validated_data
    selected = values["snapshot_id"]
    prior = BaselineSelection.objects.filter(
        request_id=values["request_id"], snapshot__interface=interface
    ).first()
    if (
        prior
        and prior.actor_id == request.user.pk
        and prior.snapshot_id == selected
        and prior.snapshot.interface_id == pk
    ):
        return Response({"snapshot_id": selected})
    if prior or interface.current_id != selected or interface.baseline_id == selected:
        audit("conflict")
        return Response(
            {"detail": "Selection changed. Refresh and review again."}, status=409
        )
    try:
        with transaction.atomic():
            BaselineSelection.objects.create(
                **values, previous=interface.baseline, actor=request.user
            )
    except IntegrityError:
        audit("conflict")
        return Response({"detail": "Conflicting selection."}, status=409)
    interface.baseline_id = selected
    interface.save(update_fields=["baseline"])
    audit("selected")
    return Response({"snapshot_id": selected})


class FlowFilter(Page):
    protocol = serializers.ChoiceField(choices=PROTOCOLS, required=False)


@never_cache
@api_view(["GET"])
def flows(request, pk):
    form = FlowFilter(data=request.query_params)
    form.is_valid(raise_exception=True)
    args = form.validated_data
    capture = get_object_or_404(
        CaptureSession.objects.filter(
            snapshot__interface__in=scope(request.user)
        ).select_related("snapshot__delivery", "snapshot__interface__agent"),
        pk=pk,
    )
    allowed = admin(request.user, capture.snapshot.interface.agent.workspace_id)
    if capture.snapshot.delivery.state != "indexed":
        return Response(
            {"detail": "Capture indexing " + capture.snapshot.delivery.state + "."},
            status=503,
        )
    try:
        rows = retrieve(capture)
    except Unavailable:
        return Response({"detail": "Flow search unavailable."}, status=503)
    trend = [dict(at=r["at"], protocol=r["protocol"], bytes=r["bytes"]) for r in rows]
    if "protocol" in args:
        rows = [r for r in rows if r["protocol"] == args["protocol"]]
    start = (args["page"] - 1) * 25
    page = rows[start : start + 25]
    if not allowed:
        page = [
            dict(row, src="masked", dst="masked", src_port=None, dst_port=None)
            for row in page
        ]
    return Response(dict(count=len(rows), results=page, trend=trend))
