"""Record operator-approved package determinations, without probing a device."""

import re

from accounts.models import Audit
from agents.models import Agent
from django.db import transaction
from django.db.models import OuterRef, Subquery
from telemetry.serializers import SECRET

from .feeds import cve_id, digest, require, timestamp
from .models import Advisory, PackageStatus, VendorReview

STATUSES = ("affected", "fixed", "not_affected", "under_investigation")


def field(value, pattern=r"[a-zA-Z0-9][a-zA-Z0-9+~._:@/-]{0,127}"):
    require(
        isinstance(value, str)
        and re.fullmatch(pattern, value)
        and not SECRET.search(value)
    )
    return value


@transaction.atomic
def record(workspace, data):
    require(
        isinstance(data, dict)
        and set(data) == {"agent_id", "observed", "inventory", "assessments"}
    )
    require(isinstance(data["agent_id"], str))
    agent = Agent.objects.select_for_update().get(
        workspace_id=workspace, pk=data["agent_id"]
    )
    observed = timestamp(data["observed"])
    inventory = data["inventory"]
    rows = data["assessments"]
    require(
        isinstance(inventory, dict)
        and 0 < len(inventory) <= 2000
        and isinstance(rows, list)
        and len(rows) <= 500
    )
    for key, value in inventory.items():
        field(key)
        field(value)
    current = VendorReview.objects.filter(agent=agent).order_by("-observed").first()
    fingerprint = digest(data)
    if current:
        if current.digest == fingerprint:
            return current
        require(observed > current.observed)
    review = VendorReview.objects.create(
        agent=agent, observed=observed, digest=fingerprint, package_count=len(inventory)
    )
    packages = []
    seen = set()
    for row in rows:
        require(
            isinstance(row, dict)
            and set(row)
            == {"package", "installed", "cve", "status", "fixed", "reference"}
        )
        package = field(row["package"])
        installed = field(row["installed"])
        key = cve_id(row["cve"])
        require(
            inventory.get(package) == installed
            and (key, package) not in seen
            and row["status"] in STATUSES
        )
        seen.add((key, package))
        packages.append(
            PackageStatus(
                review=review,
                advisory_id=key,
                package=package,
                installed=installed,
                status=row["status"],
                fixed=field(row["fixed"]) if row["fixed"] != "" else "",
                reference=field(row["reference"], r"[a-zA-Z0-9][A-Za-z0-9_.:-]{0,159}"),
            )
        )
    keys = {package.advisory_id for package in packages}
    require(
        Advisory.objects.filter(pk__in=keys, withdrawn=False, citations__isnull=False)
        .distinct()
        .count()
        == len(keys)
    )
    PackageStatus.objects.bulk_create(packages)
    Audit.objects.create(
        workspace_id=workspace, action="advisory.vendor_review", target=str(review.pk)
    )
    return review


def latest_reviews(workspace):
    latest = VendorReview.objects.filter(agent_id=OuterRef("agent_id")).order_by(
        "-observed"
    )
    return VendorReview.objects.filter(
        agent__workspace_id=workspace, pk=Subquery(latest.values("pk")[:1])
    )
