"""Offline operator evidence. No execution or target access."""

import hashlib
import re
from collections import Counter
from datetime import UTC, datetime, timedelta
from ipaddress import ip_address
from xml.etree import ElementTree as ET

from accounts.models import Audit, Membership
from agents.models import Agent
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.cache import never_cache
from incidents.views import Page, page_data
from rest_framework import serializers
from rest_framework.decorators import api_view, parser_classes, throttle_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import BaseParser
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle

from .models import LabAsset, ServiceFinding, ServiceReport

STATES = (
    "open",
    "closed",
    "filtered",
    "unfiltered",
    "open|filtered",
    "closed|filtered",
)
# Only this vocabulary is safe to project to a restricted viewer.
KNOWN = set(
    "http https ssh smtp domain dns ftp imap pop3 telnet mysql postgresql redis ntp snmp netbios-ssn microsoft-ds http-proxy ssl/http ms-wbt-server mqtt ldap ldaps dhcp".split()
)


def membership(request, workspace, write=False):
    rows = request.user.memberships
    if write:
        rows = rows.select_for_update()
    member = get_object_or_404(rows, workspace_id=workspace)
    if write and member.role != Membership.Role.ADMIN:
        raise PermissionDenied()
    return member.role == Membership.Role.ADMIN


def audit(request, workspace, action, key):
    Audit.objects.create(
        workspace_id=workspace,
        actor=request.user,
        action="network." + action,
        target=str(key),
    )


def args(cls, data):
    if not isinstance(data, dict) or set(data) - set(cls().fields):
        raise ValidationError("Unexpected fields.")
    form = cls(data=data)
    form.is_valid(raise_exception=True)
    return form.validated_data


def literal(value):
    if "%" in value or "/" in value:
        raise ValueError
    address = ip_address(value)
    if (
        address.is_unspecified
        or address.is_multicast
        or getattr(address, "ipv4_mapped", None)
    ):
        raise ValueError
    return str(address)


class AssetAddress(serializers.Serializer):
    target = serializers.CharField(max_length=45)

    def validate_target(self, value):
        try:
            return literal(value)
        except ValueError:
            raise ValidationError("One exact unicast IP address is required.") from None


class Approval(AssetAddress):
    role = serializers.ChoiceField(
        choices=["unknown", "workstation", "database", "web", "gateway", "other"],
        default="unknown",
    )
    exposure = serializers.ChoiceField(
        choices=["unknown", "expected", "unexpected"], default="unknown"
    )
    reachability = serializers.ChoiceField(
        choices=["unknown", "local", "internal", "external"], default="unknown"
    )
    agent_id = serializers.UUIDField(required=False)
    fixture = serializers.BooleanField(default=False)
    authorized = serializers.BooleanField()


def asset_data(asset, admin):
    return dict(
        id=asset.id,
        role=asset.role,
        exposure=asset.exposure,
        reachability=asset.reachability,
        target=asset.target if admin else "masked",
        agent_id=asset.agent_id,
        approved=asset.approved,
        retired=asset.retired,
        fixture=asset.fixture,
    )


@never_cache
@api_view(["GET", "POST"])
@transaction.atomic
def assets(request, workspace):
    admin = membership(request, workspace, request.method == "POST")
    rows = LabAsset.objects.filter(workspace_id=workspace)
    if request.method == "GET":
        return Response(
            page_data(
                request, rows.order_by("-approved"), lambda a: asset_data(a, admin)
            )
        )
    values = args(Approval, request.data)
    if not values.pop("authorized"):
        raise PermissionDenied()
    target = values.pop("target")
    if "agent_id" in values:
        get_object_or_404(Agent, workspace_id=workspace, pk=values["agent_id"])
    asset, new = LabAsset.objects.get_or_create(
        workspace_id=workspace,
        target=target,
        retired=None,
        defaults={**values, "approved_by": request.user},
    )
    if not new:
        return Response({"detail": "Target already approved."}, status=409)
    audit(request, workspace, "asset.approved", asset.pk)
    return Response(asset_data(asset, admin), status=201)


@never_cache
@api_view(["POST"])
def lookup(request, workspace):
    """Resolve an active approval against stored reports. Keep IPs out of URLs."""
    if not membership(request, workspace):
        raise PermissionDenied()
    target = args(AssetAddress, request.data)["target"]
    asset = LabAsset.objects.filter(
        workspace_id=workspace, target=target, retired__isnull=True
    ).first()
    if asset is None:
        return Response(
            {"detail": "No active approval for this IP in this workspace."}, status=404
        )
    latest = asset.reports.values_list("pk", flat=True).first()
    return Response(dict(asset=asset.pk, report=latest, fixture=asset.fixture))


@api_view(["POST"])
@transaction.atomic
def retire(request, workspace, pk):
    membership(request, workspace, True)
    asset = get_object_or_404(
        LabAsset.objects.select_for_update(), workspace_id=workspace, pk=pk
    )
    if not asset.retired:
        asset.retired = timezone.now()
        asset.save(update_fields=["retired"])
        audit(request, workspace, "asset.retired", pk)
    return Response(status=204)


class XML(BaseParser):
    media_type = "application/xml"

    def parse(self, stream, media_type=None, parser_context=None):
        body = stream.read(262145)
        if not body or len(body) > 262144:
            raise ValidationError("Expected at most 256 KiB of XML.")
        return body


class LimitedTree(ET.TreeBuilder):
    depth = nodes = 0

    def doctype(self, *args):
        raise ValueError

    def start(self, tag, attrs):
        self.depth += 1
        self.nodes += 1
        if (
            self.depth > 12
            or self.nodes > 10000
            or tag in ("script", "hostscript", "prescript", "postscript")
        ):
            raise ValueError
        return super().start(tag, attrs)

    def end(self, tag):
        self.depth -= 1
        return super().end(tag)


def label(node, key, limit):
    """Keep only short catalog labels. Ignore banners, paths and arbitrary text."""
    value = node.get(key, "").strip() if node is not None else ""
    if (
        not value
        or len(value) > limit
        or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9 ._+()~-]*", value)
    ):
        return ""
    if re.search(
        r"(?i)password|token|secret|cookie|authorization|bearer|api.key", value
    ):
        return ""
    return value


def parse(body):
    tree = ET.fromstring(body, parser=ET.XMLParser(target=LimitedTree()))
    if tree.tag != "nmaprun" or tree.get("scanner", "nmap") != "nmap":
        raise ValueError
    reported = datetime.fromtimestamp(int(tree.attrib["start"]), UTC)
    if reported.year < 1997 or reported > timezone.now() + timedelta(minutes=5):
        raise ValueError
    hosts = tree.findall("host")
    if not 1 <= len(hosts) <= 64 or hosts != tree.findall(".//host"):
        raise ValueError
    records = {}
    count = 0
    for host in hosts:
        addresses = [a for a in host.findall("address") if a.get("addrtype") != "mac"]
        (address,) = addresses
        target = literal(address.attrib["addr"])
        if target in records or address.get("addrtype") != (
            "ipv6" if ":" in target else "ipv4"
        ):
            raise ValueError
        matches = host.findall("os/osmatch")
        if len(matches) > 32 or len(host.findall("ports")) > 1:
            raise ValueError
        guesses = []
        for match in matches:
            accuracy = int(match.attrib["accuracy"])
            if not 0 <= accuracy <= 100:
                raise ValueError
            if guess := label(match, "name", 96):
                guesses.append((accuracy, guess))
        confidence, guess = max(guesses, default=(None, ""))
        ports = {}
        for port in host.findall("ports/port"):
            count += 1
            key = (port.attrib["protocol"], int(port.attrib["portid"]))
            if (
                count > 2048
                or key in ports
                or key[0] not in ("tcp", "udp", "sctp")
                or not 1 <= key[1] <= 65535
            ):
                raise ValueError
            (node,) = port.findall("state")
            state = node.attrib["state"]
            service = port.find("service")
            name = service.get("name", "").lower() if service is not None else ""
            if (
                state not in STATES
                or len(port.findall("service")) > 1
                or not re.fullmatch("[a-z0-9_.+/-]{0,48}", name)
            ):
                raise ValueError
            ports[key] = dict(
                protocol=key[0], port=key[1], state=state, service=name or None
            )
            for attr in ("product", "version"):
                if val := label(service, attr, 64):
                    ports[key][attr] = val
            if service is not None:
                cpes = []
                for cpe_node in service.findall("cpe"):
                    raw_cpe = (cpe_node.text or "").strip()
                    if (
                        len(cpes) >= 4
                        or not raw_cpe
                        or not re.fullmatch(
                            r"cpe:(?:/|2\.3:)[aho]:[a-zA-Z0-9._:/~*-]{1,120}", raw_cpe
                        )
                    ):
                        raise ValueError
                    cpes.append(raw_cpe)
                if cpes:
                    ports[key]["cpes"] = sorted(set(cpes))
        records[target] = dict(
            ports=[ports[k] for k in sorted(ports)],
            os_guess=guess,
            os_confidence=confidence,
            coverage="partial"
            if ports or host.find("ports/extraports") is not None
            else "unknown",
        )
    if count != len(tree.findall(".//port")) or len(tree.findall(".//address")) != sum(
        len(h.findall("address")) for h in hosts
    ):
        raise ValueError
    return reported, records


class ImportRate(UserRateThrottle):
    scope = "report"
    rate = "10/min"


@never_cache
@api_view(["POST"])
@parser_classes([XML])
@throttle_classes([ImportRate])
@transaction.atomic
def upload(request, workspace):
    membership(request, workspace, True)
    try:
        reported, records = parse(request.data)
    except (
        ET.ParseError,
        KeyError,
        ValueError,
        TypeError,
        OverflowError,
        LookupError,
        OSError,
    ):
        audit(request, workspace, "import.rejected", "xml")
        return Response(
            {
                "detail": "Invalid or unsupported report. Require bounded, DTD-free Nmap XML."
            },
            status=400,
        )
    approved = {
        a.target: a
        for a in LabAsset.objects.select_for_update()
        .filter(workspace_id=workspace, retired=None, target__in=records)
        .order_by("pk")
    }
    if approved.keys() != records.keys():
        audit(request, workspace, "import.denied", "scope")
        return Response(
            {"detail": "Every host requires an exact approved target."}, status=403
        )
    if "asset" in request.query_params:
        selected = serializers.UUIDField().run_validation(request.query_params["asset"])
        if len(approved) != 1 or next(iter(approved.values())).pk != selected:
            audit(request, workspace, "import.denied", "asset")
            return Response(
                {"detail": "The report must contain only the selected approved asset."},
                status=403,
            )
    digest = hashlib.sha256(request.data).hexdigest()
    results = []
    for target, asset in approved.items():
        prior = asset.reports.filter(reported=reported).first()
        if (
            prior
            and prior.digest != digest
            and any(getattr(prior, k) != v for k, v in records[target].items())
        ):
            transaction.set_rollback(True)
            return Response(
                {"detail": "Conflicting reports for the same asset and time."},
                status=409,
            )
        report = prior or asset.reports.create(
            imported_by=request.user,
            reported=reported,
            digest=digest,
            **records[target],
        )
        audit(
            request,
            workspace,
            "import.duplicate" if prior else "import.accepted",
            report.pk,
        )
        if not prior:
            detect(report)
        results.append(dict(id=report.pk, asset=asset.pk, duplicate=bool(prior)))
    return Response(
        {"reports": results},
        status=200 if all(r["duplicate"] for r in results) else 201,
    )


def summary(report):
    return dict(
        id=report.pk,
        asset=report.asset_id,
        reported=report.reported,
        imported=report.imported,
        source="Operator Nmap XML",
        coverage=report.coverage,
        states=dict(Counter(p["state"] for p in report.ports)),
        count=len(report.ports),
    )


@never_cache
@api_view(["GET"])
def history(request, workspace, pk):
    membership(request, workspace)
    asset = get_object_or_404(LabAsset, pk=pk, workspace_id=workspace)
    return Response(page_data(request, asset.reports.all(), summary))


def compare(before, after):
    def keyed(report):
        return {(p["protocol"], p["port"]): p for p in report.ports} if report else {}

    old, new = keyed(before), keyed(after)
    for key in sorted(old.keys() | new.keys()):
        a, b = old.get(key), new.get(key)
        if not b:
            change = "not observed"
        elif not a:
            change = "first observed"
        elif a["state"] == "closed" and b["state"] == "open":
            change = "newly open"
        elif a["state"] == "open" and b["state"] == "closed":
            change = "confirmed closure"
        elif (
            a["state"] == b["state"] == "open"
            and a["service"]
            and b["service"]
            and a["service"] != b["service"]
        ):
            change = "service changed"
        else:
            change = "unchanged" if a == b else "inconclusive"
        yield dict(protocol=key[0], port=key[1], before=a, after=b, change=change)


def safe_service(value, admin):
    return value if admin or not value or value in KNOWN else "other"


class Filter(Page):
    before = serializers.UUIDField(required=False)
    protocol = serializers.ChoiceField(choices=["tcp", "udp", "sctp"], required=False)
    change = serializers.CharField(max_length=32, required=False)
    state = serializers.ChoiceField(choices=STATES, required=False)


@never_cache
@api_view(["GET"])
def detail(request, workspace, pk):
    admin = membership(request, workspace)
    params = args(Filter, request.query_params)
    report = get_object_or_404(
        ServiceReport.objects.select_related("asset"),
        pk=pk,
        asset__workspace_id=workspace,
    )
    older = report.asset.reports.filter(reported__lt=report.reported)
    before = (
        get_object_or_404(older, pk=params["before"])
        if "before" in params
        else older.first()
    )
    rows = []
    for row in compare(before, report):
        if any(k in params and params[k] != row[k] for k in ("protocol", "change")):
            continue
        if "state" in params and (row["after"] or {}).get("state") != params["state"]:
            continue
        if not admin:
            row["port"] = None
        for key in ("before", "after"):
            v = row[key]
            if v:
                row[key] = dict(
                    state=v["state"],
                    service=safe_service(v["service"], admin),
                    product=v.get("product") if admin else None,
                    version=v.get("version") if admin else None,
                    cpes=v.get("cpes", []) if admin else [],
                )
        rows.append(row)
    start = (params["page"] - 1) * 25
    return Response(
        dict(
            asset=asset_data(report.asset, admin),
            os_guess=report.os_guess if admin else None,
            os_confidence=report.os_confidence if admin else None,
            report=summary(report),
            before=summary(before) if before else None,
            operator=report.imported_by_id if admin else None,
            digest=report.digest if admin else None,
            count=len(rows),
            results=rows[start : start + 25],
        )
    )


def detect(report):
    """Asset locked by the import. Check both neighbors on late arrival."""
    rows = report.asset.reports
    earlier = rows.filter(reported__lt=report.reported).first()
    later = rows.filter(reported__gt=report.reported).order_by("reported").first()
    for a, b in ((earlier, report), (report, later)):
        if not a or not b:
            continue
        existing = set(b.findings.values_list("protocol", "port"))
        findings = [
            ServiceFinding(before=a, after=b, protocol=r["protocol"], port=r["port"])
            for r in compare(a, b)
            if r["change"] == "newly open"
            and (r["protocol"], r["port"]) not in existing
        ]
        ServiceFinding.objects.bulk_create(findings, batch_size=250)
        Audit.objects.bulk_create(
            [
                Audit(
                    workspace_id=report.asset.workspace_id,
                    target=str(f.pk),
                    action="network.service.open",
                )
                for f in findings
            ],
            batch_size=250,
        )


def scoped_findings(workspace):
    return ServiceFinding.objects.filter(
        after__asset__workspace_id=workspace, before__asset__workspace_id=workspace
    ).select_related(
        "after__asset",
        "before",
        "assessment__job__stream__agent",
        "assessment__job__alert__incident",
    )


def evidence(f, admin):
    if f.before.asset_id != f.after.asset_id or f.before.reported >= f.after.reported:
        return None

    def observation_at(report):
        return next(
            (
                r
                for r in report.ports
                if (r["port"], r["protocol"]) == (f.port, f.protocol)
            ),
            {},
        )

    prior = observation_at(f.before)
    current = observation_at(f.after)
    if prior.get("state") != "closed" or current.get("state") != "open":
        return None
    asset = f.after.asset
    incident = None
    review = "unlinked" if not asset.agent_id else "pending"
    entry = getattr(f, "assessment", None)
    if entry:
        job = entry.job
        alert = getattr(job, "alert", None)
        if (
            job.stream.agent_id != asset.agent_id
            or job.stream.agent.workspace_id != asset.workspace_id
            or job.stream.detector != "service_open"
            or (alert and alert.incident.stream_id != job.stream_id)
        ):
            return None
        if alert:
            incident = alert.incident_id
        review = "alert" if alert else "expected"
    return dict(
        incident=incident,
        review=review,
        id=f.id,
        role=asset.role,
        exposure=asset.exposure,
        reachability=asset.reachability,
        rule=f.rule,
        created=f.created,
        asset=asset.id,
        fixture=asset.fixture,
        target=masked_target(asset, admin),
        protocol=f.protocol,
        port=f.port if admin else None,
        service=safe_service(current["service"], admin),
        before=summary(f.before),
        after=summary(f.after),
    )


def masked_target(asset, admin):
    return asset.target if admin else "masked"


@never_cache
@api_view(["GET"])
def findings(request, workspace):
    admin = membership(request, workspace)
    rows = scoped_findings(workspace)
    if "report" in request.query_params:
        report = serializers.UUIDField().run_validation(request.query_params["report"])
        rows = rows.filter(after_id=report)
    return Response(page_data(request, rows, lambda r: evidence(r, admin)))


@never_cache
@api_view(["GET"])
def finding(request, workspace, pk):
    admin = membership(request, workspace)
    record = get_object_or_404(scoped_findings(workspace), pk=pk)
    data = evidence(record, admin)
    if data is None:
        return Response({"detail": "Evidence unavailable."}, status=503)
    return Response(data)
