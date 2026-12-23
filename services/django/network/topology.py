"""Evidence projection bounded independently of workspace history."""

from collections import Counter

from agents.models import Agent
from django.views.decorators.cache import never_cache
from incidents.views import page_data
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import IdentitySnapshot, LabAsset, NetworkInterface
from .reports import compare, membership, safe_service
from .views import masked, observation


@never_cache
@api_view(["GET"])
def runs(request, workspace):
    admin = membership(request, workspace)
    kind = serializers.ChoiceField(choices=["route", "capture"]).run_validation(
        request.query_params.get("kind")
    )
    rows = (
        IdentitySnapshot.objects.filter(
            interface__agent__workspace_id=workspace, **{kind + "__isnull": False}
        )
        .select_related(
            "delivery",
            "interface__agent",
            "change__previous",
            "selection",
            "capture",
            "route",
        )
        .prefetch_related("route__hops", "change__windows")
        .order_by("-" + kind + ("__at" if kind == "route" else "__ended"), "pk")
    )

    def render(row):
        return dict(
            agent=row.interface.agent.name,
            interface=row.interface.name,
            id=row.interface_id,
            source=row.interface.source,
            reading=observation(row, admin),
        )

    return Response(page_data(request, rows, render))


@never_cache
@api_view(["GET"])
def topology(request, workspace):
    admin = membership(request, workspace)
    truncated = False

    def take(rows, limit=12):
        nonlocal truncated
        items = list(rows[: limit + 1])
        truncated |= len(items) > limit
        return items[:limit]

    agents = {
        a.pk: dict(id=a.pk, name=a.name)
        for a in take(
            Agent.objects.filter(workspace_id=workspace).order_by("-registered_at")
        )
    }
    assets = []
    edges = []
    for a in take(
        LabAsset.objects.filter(workspace_id=workspace, retired=None).order_by(
            "-approved"
        )
    ):
        pair = list(a.reports.all()[:2])
        if not pair:
            continue
        latest = pair[0]
        diffs = Counter()
        changed = []
        if len(pair) > 1:
            for row in compare(pair[1], latest):
                if row["change"] not in ("unchanged", "inconclusive", "not observed"):
                    diffs[row["change"]] += 1
                    if len(changed) < 8:
                        val = row["after"] or row["before"]
                        changed.append(
                            dict(
                                service=safe_service(val["service"], admin),
                                protocol=row["protocol"],
                                port=row["port"] if admin else None,
                                change=row["change"],
                            )
                        )
        assets.append(
            dict(
                id=a.pk,
                target=masked(a.target, admin),
                report=latest.pk,
                at=latest.reported,
                fixture=a.fixture,
                changes=changed,
                counts=diffs,
            )
        )
        if a.agent_id in agents:
            edges.append(
                dict(
                    agent=a.agent_id,
                    kind="approved association",
                    at=a.approved,
                    endpoint="Asset " + str(a.pk)[:8],
                    asset=a.pk,
                    report=latest.pk,
                    fixture=a.fixture,
                )
            )

    def add(row, kind, at, endpoint):
        a = row.interface.agent
        agents[a.pk] = dict(id=a.pk, name=a.name)
        edges.append(
            dict(
                agent=a.pk,
                kind=kind,
                at=at,
                endpoint=masked(endpoint, admin),
                interface=row.interface_id,
                event=row.delivery.event_id,
                fixture=row.interface.source == "fixture",
            )
        )

    interfaces = (
        NetworkInterface.objects.filter(agent__workspace_id=workspace)
        .select_related("current__delivery", "agent")
        .order_by("-current__observed", "pk")
    )
    for i in take(interfaces):
        row = i.current
        if row:
            row.interface = i
            gateways = row.identity["gateways"]
            truncated |= len(gateways) > 4
            for addr in gateways[:4]:
                add(row, "default gateway", row.observed, addr)
    snapshots = IdentitySnapshot.objects.filter(
        interface__agent__workspace_id=workspace
    ).select_related("interface__agent", "delivery")
    for row in take(
        snapshots.filter(route__isnull=False)
        .select_related("route")
        .prefetch_related("route__hops", "change__windows")
        .order_by("-route__at", "pk"),
        4,
    ):
        for hop in row.route.hops.all():
            if hop.address is not None:
                add(row, f"reply at hop {hop.ttl}", row.route.at, hop.address)
    for row in take(
        snapshots.filter(capture__isnull=False)
        .select_related("capture")
        .order_by("-capture__ended", "pk"),
        4,
    ):
        for summary in take(row.capture.flows.order_by("ordinal"), 6):
            v = summary.metadata
            remote = v["dst"] if v["direction"] == "out" else v["src"]
            add(row, f"{v['protocol']} flow {v['direction']}", v["at"], remote)
    return Response(
        dict(
            agents=list(agents.values()),
            assets=assets,
            edges=edges,
            truncated=truncated,
        )
    )
