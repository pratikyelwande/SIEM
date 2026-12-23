"""Local advisory evidence, restricted to an exact, current vendor assessment."""

from datetime import timedelta

from detection.models import RuleEvidence
from django.db import transaction
from django.utils import timezone
from network.reports import evidence

from .models import Feed, PackageStatus, VendorReview

LIFETIME = timedelta(hours=48)


def lookup(entry):
    finding = entry.finding
    if not finding:
        return "insufficient_evidence", []
    asset = finding.after.asset
    agent = entry.job.stream.agent
    if (
        agent.pk != asset.agent_id
        or agent.workspace_id != asset.workspace_id
        or not evidence(finding, False)
    ):
        return "insufficient_evidence", []
    row = next(
        r
        for r in finding.after.ports
        if r["port"] == finding.port and r["protocol"] == finding.protocol
    )
    if not row.get("version") or not row.get("product"):
        return "insufficient_evidence", []
    review = VendorReview.objects.filter(agent=agent).order_by("-observed").first()
    if not review:
        return "vendor_review_required", []
    if (
        abs(review.observed - finding.after.reported) > LIFETIME
        or timezone.now() - review.observed > LIFETIME
    ):
        return "stale_review", []
    matched = list(
        PackageStatus.objects.filter(
            review=review,
            package=row["product"],
            installed=row["version"],
            advisory__withdrawn=False,
        ).order_by("pk")[:26]
    )
    if len(matched) > 25:
        return "review_limit", []
    if not matched:
        return "vendor_review_required", []
    return "reviewed", [r.pk for r in matched]


@transaction.atomic
def refresh(pk):
    item = RuleEvidence.objects.select_for_update().get(pk=pk)
    state, keys = lookup(item)
    if (item.enrichment, item.advisories) != (state, keys):
        item.enrichment, item.advisories = state, keys
        item.save(update_fields=["enrichment", "advisories"])


def projection(entry):
    """Recheck cached associations and withdrawal at read time."""
    if not entry.finding_id:
        return "insufficient_evidence", []
    if entry.enrichment == "pending":
        return "pending", []
    agent = entry.job.stream.agent
    current = VendorReview.objects.filter(agent=agent).order_by("-observed").first()
    if not entry.advisories:
        return entry.enrichment, []
    now = timezone.now()
    if not current or now - current.observed > LIFETIME:
        return "stale_review", []
    rows = list(
        PackageStatus.objects.filter(
            pk__in=entry.advisories, review=current, advisory__withdrawn=False
        )
        .select_related("advisory")
        .prefetch_related("advisory__citations")
    )
    if len(rows) != len(entry.advisories):
        return "refresh_required", []
    feeds = {f.source: f for f in Feed.objects.all()}
    result = []
    for row in rows:
        providers = set()
        checks = []
        fresh = set()
        for citation in row.advisory.citations.all():
            if citation.summary == "Withdrawn OSV record.":
                continue
            p = citation.source
            providers.add(p)
            feed = feeds.get(p)
            # KEV replaces its full catalog. A single ID refresh never renews unrelated records.
            checked = feed.succeeded if p == "kev" and feed else citation.checked
            if checked:
                checks.append(checked)
            if (
                feed
                and not feed.error
                and feed.succeeded
                and checked
                and now - min(checked, feed.succeeded) <= LIFETIME
            ):
                fresh.add(p)
        status = {
            "affected": "applicable",
            "not_affected": "not_applicable",
            "fixed": "fixed",
            "under_investigation": "uncertain",
        }[row.status]
        if not fresh.difference({"kev"}):
            status = "stale_or_offline"
        result.append(
            dict(
                cve=row.advisory_id,
                status=status,
                kev=status == "applicable" and "kev" in fresh,
                reviewed=current.observed,
                providers=sorted(providers),
                checked=max(checks, default=None),
            )
        )
    return (
        "stale_or_offline"
        if any(r["status"] == "stale_or_offline" for r in result)
        else "reviewed"
    ), result
