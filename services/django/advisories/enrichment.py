"""Local advisory evidence: vendor assessments first, cached NVD/OSV ranges second."""

import os
import re
from datetime import timedelta

from detection.models import RuleEvidence
from django.db import transaction
from django.utils import timezone
from network.reports import evidence

from .models import Citation, Feed, PackageStatus, VendorReview

LIFETIME = timedelta(hours=48)
NUMERIC_VERSION = re.compile(r"^v?(\d+(?:\.\d+){0,5})$")


def parse_version(raw):
    """Conservative numeric dot-version parser. Returns None if distro/pre-release suffix is ambiguous."""
    if not isinstance(raw, str):
        return None
    m = NUMERIC_VERSION.fullmatch(raw.strip())
    if not m:
        return None
    return tuple(int(part) for part in m.group(1).split("."))


def compare_versions(a, b):
    pa, pb = parse_version(a), parse_version(b)
    if pa is None or pb is None:
        return None
    width = max(len(pa), len(pb))
    pa = pa + (0,) * (width - len(pa))
    pb = pb + (0,) * (width - len(pb))
    return -1 if pa < pb else (1 if pa > pb else 0)


def cpe_parts(cpe):
    """Return (product, version) from a CPE 2.2 or 2.3 string when present."""
    if not isinstance(cpe, str):
        return None, None
    if cpe.startswith("cpe:2.3:"):
        parts = cpe.split(":")
        if len(parts) < 6:
            return None, None
        product = parts[4].lower() if parts[4] not in ("", "*", "-") else None
        version = parts[5] if parts[5] not in ("", "*", "-") else None
        return product, version
    if cpe.startswith("cpe:/"):
        parts = cpe[5:].split(":")
        if len(parts) < 3:
            return None, None
        product = parts[2].lower() or None
        version = parts[3] if len(parts) > 3 and parts[3] else None
        return product, version
    return None, None


def extract_identity(row):
    """Extract (product, version, cpes) from a normalized port observation."""
    product = (row.get("product") or "").strip().lower() or None
    version = (row.get("version") or "").strip() or None
    cpes = list(row.get("cpes") or [])
    for cpe in cpes:
        cp, cv = cpe_parts(cpe)
        if not product and cp:
            product = cp
        if not version and cv:
            version = cv
    return product, version, cpes


def match_cached_range(product, version, cpes):
    """Match product/version/CPE against cached NVD & OSV citations (never port number alone)."""
    if not product or not version:
        return []
    matches = {}
    citations = (
        Citation.objects.filter(
            source__in=("nvd", "osv"),
            advisory__withdrawn=False,
        )
        .exclude(affected=[])
        .exclude(summary="Withdrawn OSV record.")
        .select_related("advisory")
        .order_by("advisory_id", "source")[:500]
    )
    for cite in citations:
        basis = "nvd_cpe" if cite.source == "nvd" else "osv_pkg"
        status = None
        for entry in cite.affected or []:
            if entry.get("kind") == "cpe":
                cp, cv = cpe_parts(entry.get("criteria", ""))
                if not cp or (
                    cp != product and not any(cpe_parts(c)[0] == cp for c in cpes)
                ):
                    continue
                if cv is not None:
                    cmp_exact = compare_versions(version, cv)
                    if cmp_exact == 0:
                        status = "applicable"
                        break
                    if cmp_exact is not None and status is None:
                        status = "not_applicable"
                    continue
                # Bound checks
                applicable = True
                decidable = False
                for key, op in (
                    ("start_inc", ">="),
                    ("start_exc", ">"),
                    ("end_inc", "<="),
                    ("end_exc", "<"),
                ):
                    bound = entry.get(key)
                    if not bound:
                        continue
                    decidable = True
                    cmp_val = compare_versions(version, bound)
                    if cmp_val is None:
                        applicable = None
                        break
                    ok = (
                        cmp_val >= 0
                        if op == ">="
                        else cmp_val > 0
                        if op == ">"
                        else cmp_val <= 0
                        if op == "<="
                        else cmp_val < 0
                    )
                    if not ok:
                        applicable = False
                        break
                if decidable:
                    if applicable is True:
                        status = "applicable"
                        break
                    if applicable is False and status is None:
                        status = "not_applicable"
                    elif applicable is None and status is None:
                        status = "insufficient_evidence"
            elif entry.get("kind") == "pkg":
                name = (entry.get("name") or "").strip().lower()
                if name != product:
                    continue
                if version in (entry.get("versions") or []):
                    status = "applicable"
                    break
                decided = False
                for rng in entry.get("ranges") or []:
                    intro, fixed = rng.get("introduced"), rng.get("fixed")
                    if fixed:
                        cmp_fix = compare_versions(version, fixed)
                        cmp_intro = (
                            0
                            if not intro or intro == "0"
                            else compare_versions(version, intro)
                        )
                        if cmp_fix is None or cmp_intro is None:
                            if status is None:
                                status = "insufficient_evidence"
                            continue
                        decided = True
                        if cmp_intro >= 0 and cmp_fix < 0:
                            status = "applicable"
                            break
                        if status is None:
                            status = "not_applicable"
                if status == "applicable":
                    break
                if not decided and entry.get("versions") and status is None:
                    status = "not_applicable"
        if status is not None:
            prior = matches.get(cite.advisory_id)
            if prior is None or (
                prior["status"] != "applicable" and status == "applicable"
            ):
                matches[cite.advisory_id] = dict(
                    cve=cite.advisory_id,
                    status=status,
                    basis=basis,
                    provider=cite.source,
                )
    return list(matches.values())[:25]


def lookup(entry):
    finding = entry.finding
    if not finding:
        return "insufficient_evidence", [], []
    asset = finding.after.asset
    agent = entry.job.stream.agent
    if (
        agent.pk != asset.agent_id
        or agent.workspace_id != asset.workspace_id
        or not evidence(finding, False)
    ):
        return "insufficient_evidence", [], []
    row = next(
        r
        for r in finding.after.ports
        if r["port"] == finding.port and r["protocol"] == finding.protocol
    )
    product, version, cpes = extract_identity(row)
    if not product or not version:
        return "insufficient_evidence", [], []
    review = VendorReview.objects.filter(agent=agent).order_by("-observed").first()
    if review:
        if (
            abs(review.observed - finding.after.reported) > LIFETIME
            or timezone.now() - review.observed > LIFETIME
        ):
            return "stale_review", [], []
        matched = list(
            PackageStatus.objects.filter(
                review=review,
                package=row.get("product") or product,
                installed=row.get("version") or version,
                advisory__withdrawn=False,
            ).order_by("pk")[:26]
        )
        if len(matched) > 25:
            return "review_limit", [], []
        if matched:
            return "reviewed", [r.pk for r in matched], []
    # Fallback only to cached NVD/OSV affected ranges; never look up by port alone.
    ranges = match_cached_range(product, version, cpes)
    if ranges:
        return "cached_range", [], ranges
    if not review:
        return "vendor_review_required", [], []
    return "vendor_review_required", [], []


@transaction.atomic
def refresh(pk):
    item = RuleEvidence.objects.select_for_update().get(pk=pk)
    state, keys, ranges = lookup(item)
    facts = dict(item.facts or {})
    changed = False
    if facts.get("range_matches", []) != ranges:
        if ranges:
            facts["range_matches"] = ranges
        else:
            facts.pop("range_matches", None)
        changed = True
    if (item.enrichment, item.advisories) != (state, keys) or changed:
        item.enrichment, item.advisories, item.facts = state, keys, facts
        item.save(update_fields=["enrichment", "advisories", "facts"])


def _feed_freshness(advisory_ids, now):
    feeds = {f.source: f for f in Feed.objects.all()}
    citations = {}
    for c in Citation.objects.filter(advisory_id__in=advisory_ids).exclude(
        summary="Withdrawn OSV record."
    ):
        citations.setdefault(c.advisory_id, []).append(c)
    return feeds, citations


def projection(entry):
    """Recheck cached associations and withdrawal at read time."""
    if not entry.finding_id:
        return "insufficient_evidence", []
    if entry.enrichment == "pending":
        return "pending", []
    now = timezone.now()
    if entry.advisories:
        agent = entry.job.stream.agent
        current = VendorReview.objects.filter(agent=agent).order_by("-observed").first()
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
                    basis="vendor_review",
                    backport_unverified=False,
                )
            )
        return (
            "stale_or_offline"
            if any(r["status"] == "stale_or_offline" for r in result)
            else "reviewed"
        ), result
    ranges = (entry.facts or {}).get("range_matches") or []
    if ranges:
        ids = [r["cve"] for r in ranges]
        feeds, cites_by_id = _feed_freshness(ids, now)
        result = []
        for item in ranges:
            cites = cites_by_id.get(item["cve"], [])
            if not cites:
                continue
            providers = sorted({c.source for c in cites})
            checks = []
            fresh = set()
            for citation in cites:
                p = citation.source
                feed = feeds.get(p)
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
            status = item["status"]
            if not fresh.difference({"kev"}):
                status = "stale_or_offline"
            result.append(
                dict(
                    cve=item["cve"],
                    status=status,
                    kev=status == "applicable" and "kev" in fresh,
                    reviewed=None,
                    providers=providers,
                    checked=max(checks, default=None),
                    basis=item.get("basis", "cached_range"),
                    backport_unverified=True,
                )
            )
        if not result:
            return "refresh_required", []
        return (
            "stale_or_offline"
            if any(r["status"] == "stale_or_offline" for r in result)
            else "cached_range"
        ), result
    return entry.enrichment, []


def retry_due(limit=5):
    """Opt-in background retry for stale/pending public metadata outside web ingestion."""
    if os.getenv("SIEM_ALLOW_PUBLIC_ENRICHMENT") != "yes":
        return 0
    # Only refresh when explicitly approved in backend environment.
    from django.core.management import CommandError, call_command

    now = timezone.now()
    done = 0
    for feed in Feed.objects.filter(source__in=("nvd", "osv")):
        if feed.checked and now - feed.checked < timedelta(minutes=15):
            continue
        cves = list(
            PackageStatus.objects.filter(advisory__citations__source=feed.source)
            .values_list("review__agent__workspace_id", "advisory_id")
            .distinct()[:limit]
        )
        for ws, cve in cves:
            try:
                call_command(
                    "refresh_citation",
                    source=feed.source,
                    workspace_id=ws,
                    cve=cve,
                    allow_public_refresh=True,
                )
                done += 1
            except CommandError:
                break
    return done
