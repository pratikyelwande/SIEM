"""Resolve exact authorized evidence before asking the private analyst for a choice."""

from detection.queue import IDENTITY
from detection.scoring import Unavailable, internal
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache
from incidents.models import Alert
from rest_framework.decorators import api_view, throttle_classes
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle

from .models import IdentityChangeEvent
from .reports import audit, evidence, membership, scoped_findings

LIMITS = {
    "service": "An open port alone cannot establish exploitation, software version or who changed it.",
    "identity": "The snapshots establish a difference. They do not identify who made the change.",
}
INFERENCES = {
    "service": {
        "configuration": "A listener or traffic policy may have changed. Review the approved service inventory.",
        "visibility": "Different measurement conditions may explain visibility. Review the two report scopes.",
    },
    "identity": {
        "configuration": "A local profile change may explain this observation. Check the maintenance record.",
        "connectivity": "A link or network transition is possible. Review adjacent interface observations.",
    },
}


class Rate(UserRateThrottle):
    scope = "network_analyst"
    rate = "10/min"


def resolve(workspace, kind, pk, admin):
    if kind == "service":
        finding = get_object_or_404(scoped_findings(workspace), pk=pk)
        data = evidence(finding, admin)
        if not data:
            return None
        refs = [
            dict(id=data[k]["id"], at=data[k]["reported"], owner=data["asset"])
            for k in ("before", "after")
        ]
        fact = (
            "The same "
            + data["protocol"].upper()
            + " port was explicitly closed in E1 and open in E2."
        )
        return refs, fact, data["fixture"]
    if kind != "identity":
        raise ValidationError("Unknown evidence type.")
    alert = get_object_or_404(
        Alert.objects.select_related("detection__stream"),
        pk=pk,
        detection__stream__detector=IDENTITY,
        detection__stream__agent__workspace_id=workspace,
        incident__stream__agent__workspace_id=workspace,
    )
    job = alert.detection
    change = (
        IdentityChangeEvent.objects.select_related(
            "previous__delivery", "snapshot__delivery"
        )
        .filter(
            snapshot__delivery_id=job.last_id,
            snapshot__interface__agent_id=job.stream.agent_id,
            previous__interface__agent_id=job.stream.agent_id,
        )
        .first()
    )
    if not change or change.previous.interface_id != change.snapshot.interface_id:
        return None
    refs = [
        dict(id=r.delivery.event_id, at=r.observed, owner=r.interface_id)
        for r in (change.previous, change.snapshot)
    ]
    if [str(c["id"]) for c in refs] != job.event_ids:
        return None
    matched = {"mac" if w.kind == "mac" else "addresses" for w in change.windows.all()}
    changed = [
        f
        for f in change.fields
        if f not in matched
        and f
        in ("mac", "permanent_mac", "addresses", "gateways", "state", "ipv4", "ipv6")
    ]
    if not changed:
        return None
    return (
        refs,
        "Fields changed between E1 and E2 outside matching maintenance scope: "
        + ", ".join(changed)
        + ".",
        job.stream.source == "fixture",
    )


@never_cache
@api_view(["POST"])
@throttle_classes([Rate])
def analyze(request, workspace, kind, pk):
    admin = membership(request, workspace)
    if request.data not in ({"question": "explain"}, {"question": "actor"}):
        raise ValidationError("Choose a supported evidence question.")
    resolved = resolve(workspace, kind, pk, admin)
    report = dict(
        status="abstained",
        citations=[],
        observation=None,
        inference=None,
        limit="Insufficient evidence. Both authorized observations are required.",
        fixture=False,
    )
    if resolved:
        citations, fact, fixture = resolved
        report.update(
            citations=citations, observation=fact, fixture=fixture, limit=LIMITS[kind]
        )
        if request.data["question"] == "explain":
            report["status"] = "evidence_only"
            try:
                answer = internal("network-review", dict(kind=kind, observation=fact))
                if (
                    isinstance(answer, dict)
                    and set(answer) == {"choice", "citations"}
                    and answer["citations"] == ["E1", "E2"]
                ):
                    if answer["choice"] == "insufficient":
                        report["status"] = "abstained"
                    elif answer["choice"] in INFERENCES[kind]:
                        report.update(
                            status="grounded",
                            inference=INFERENCES[kind][answer["choice"]],
                        )
            except (Unavailable, TypeError, ValueError):
                pass
    # Reauthorize after potentially slow inference. No model-supplied prose or URLs.
    membership(request, workspace)
    audit(request, workspace, "review." + report["status"], pk)
    return Response(report)
