"""Public advisory metadata only. No machine inventory leaves the local service."""

import hashlib
import json
import re
import time
from datetime import UTC, datetime, timedelta
from urllib.request import HTTPRedirectHandler, build_opener

from django.db import transaction
from django.utils import timezone

from .models import Advisory, Citation, Feed

MAX_BYTES = 8 * 1024 * 1024
CVE = r"CVE-[0-9]{4}-[0-9]{4,19}"
REFERENCE = r"[A-Za-z0-9][A-Za-z0-9._:-]{0,95}"


def require(ok):
    if not ok:
        raise ValueError("Invalid advisory metadata")


def timestamp(value, *, utc_default=False):
    require(isinstance(value, str) and "T" in value)
    result = datetime.fromisoformat(value)
    if utc_default and result.tzinfo is None:
        result = result.replace(tzinfo=UTC)
    require(
        result.tzinfo is not None and result <= timezone.now() + timedelta(minutes=5)
    )
    return result.astimezone(UTC)


def clean(value, limit=4096):
    require(isinstance(value, str) and 0 < len(value) <= limit and "\x00" not in value)
    text = " ".join(value.split())
    require(text)
    return text


def cve_id(value):
    require(isinstance(value, str) and re.fullmatch(CVE, value))
    return value


def digest(data):
    return hashlib.sha256(
        json.dumps(
            data, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def unique_fields(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs))
    return obj


def read_json(path):
    require(path.is_file() and not path.is_symlink())
    with path.open("rb") as f:
        raw = f.read(MAX_BYTES + 1)
    require(len(raw) <= MAX_BYTES)
    return json.loads(raw, object_pairs_hook=unique_fields)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def fetch_kev():
    url = "https://raw.githubusercontent.com/cisagov/kev-data/main/known_exploited_vulnerabilities.json"
    deadline = time.monotonic() + 30
    with build_opener(NoRedirect).open(url, timeout=10) as response:
        require(response.status == 200)
        raw = bytearray()
        while chunk := response.read1(65536):
            raw.extend(chunk)
            require(len(raw) <= MAX_BYTES and time.monotonic() <= deadline)
        return json.loads(raw, object_pairs_hook=unique_fields)


def replace_kev(feed, data):
    published = timestamp(data["dateReleased"])
    rows = data["vulnerabilities"]
    require(
        isinstance(rows, list)
        and type(data["count"]) is int
        and 0 < len(rows) == data["count"] <= 10000
    )
    require(not feed.published or published > feed.published)
    items = {}
    for row in rows:
        key = cve_id(row["cveID"])
        require(key not in items)
        title = clean(row["vulnerabilityName"], 512)
        items[key] = Citation(
            advisory_id=key,
            reference=key,
            source="kev",
            summary=title + " — " + clean(row["shortDescription"]),
            action=clean(row["requiredAction"]),
            updated=published,
            digest=digest(row),
        )
    Advisory.objects.bulk_create(
        [Advisory(cve=key) for key in items], ignore_conflicts=True, batch_size=500
    )
    Citation.objects.filter(source="kev").exclude(advisory_id__in=list(items)).delete()
    Citation.objects.bulk_create(
        list(items.values()),
        update_conflicts=True,
        unique_fields=["source", "reference", "advisory"],
        update_fields=["summary", "action", "updated", "digest"],
        batch_size=250,
    )
    return published


def base_score(cna):
    for key, scale in (("cvssV4_0", "4.0"), ("cvssV3_1", "3.1"), ("cvssV3_0", "3.0")):
        for metric in cna.get("metrics", []):
            if key in metric:
                score = metric[key]["baseScore"]
                require(
                    type(score) in (int, float)
                    and 0 <= score <= 10
                    and round(score, 1) == score
                )
                return score, scale
    return None, ""


def extract_nvd_affected(record):
    items = []
    for config in record.get("configurations") or []:
        for node in config.get("nodes") or []:
            for match in node.get("cpeMatch") or []:
                if match.get("vulnerable") is not True:
                    continue
                criteria = match.get("criteria")
                if not isinstance(criteria, str) or not criteria.startswith("cpe:"):
                    continue
                items.append(
                    dict(
                        kind="cpe",
                        criteria=criteria[:160],
                        start_inc=match.get("versionStartIncluding"),
                        start_exc=match.get("versionStartExcluding"),
                        end_inc=match.get("versionEndIncluding"),
                        end_exc=match.get("versionEndExcluding"),
                    )
                )
                if len(items) >= 32:
                    return items
    return items


def extract_osv_affected(data):
    items = []
    for entry in data.get("affected") or []:
        pkg = entry.get("package") or {}
        name = pkg.get("name")
        if not isinstance(name, str) or not name:
            continue
        versions = [
            v[:64]
            for v in (entry.get("versions") or [])
            if isinstance(v, str) and len(v) <= 64
        ][:64]
        ranges = []
        for rng in entry.get("ranges") or []:
            if rng.get("type") not in ("SEMVER", "ECOSYSTEM"):
                continue
            introduced = fixed = None
            for ev in rng.get("events") or []:
                if "introduced" in ev and introduced is None:
                    introduced = str(ev["introduced"])[:64]
                if "fixed" in ev and fixed is None:
                    fixed = str(ev["fixed"])[:64]
            if introduced is not None or fixed is not None:
                ranges.append(dict(introduced=introduced, fixed=fixed))
        items.append(
            dict(
                kind="pkg",
                ecosystem=str(pkg.get("ecosystem", ""))[:48],
                name=name[:128],
                versions=versions,
                ranges=ranges[:8],
            )
        )
        if len(items) >= 32:
            return items
    return items


def apply_record(source, data):
    affected = []
    if source == "nvd":
        record = data["cve"]
        ref = cve_id(record["id"])
        modified = timestamp(record["lastModified"], utc_default=True)
        ids = {ref}
        require(record.get("vulnStatus") != "Rejected")
        summary = clean(
            next((v["value"] for v in record["descriptions"] if v["lang"] == "en"), ""),
            16384,
        )
        affected = extract_nvd_affected(record)
    elif source == "cve":
        meta = data["cveMetadata"]
        ref = cve_id(meta["cveId"])
        modified = timestamp(meta["dateUpdated"])
        require(meta["state"] in ("PUBLISHED", "REJECTED"))
        withdrawn = meta["state"] == "REJECTED"
        if withdrawn:
            score, scale = None, ""
            summary = "Record rejected by the CVE Program."
        else:
            cna = data["containers"]["cna"]
            score, scale = base_score(cna)
            descriptions = [
                row["value"]
                for row in cna["descriptions"]
                if row["lang"].lower().split("-")[0] == "en"
            ]
            summary = clean(descriptions[0], 16384)
        ids = {ref}
    else:
        require(source == "osv")
        ref = data["id"]
        require(isinstance(ref, str) and re.fullmatch(REFERENCE, ref))
        modified = timestamp(data["modified"])
        aliases = data.get("aliases", [])
        require(isinstance(aliases, list) and len(aliases) <= 64)
        ids = {
            cve_id(value)
            for value in [ref, *aliases]
            if isinstance(value, str) and value.startswith("CVE-")
        }
        require(ids)
        summary = (
            "Withdrawn OSV record."
            if data.get("withdrawn")
            else clean(data.get("summary") or data["details"], 16384)
        )
        affected = [] if data.get("withdrawn") else extract_osv_affected(data)
    fingerprint = digest(data)
    prior = Citation.objects.filter(source=source, reference=ref)
    if prior.exists():
        previous = prior.first()
        if previous.digest == fingerprint:
            prior.update(checked=timezone.now())
            return modified
        require(modified > previous.updated)
        prior.delete()
    for key in sorted(ids):
        row, _ = Advisory.objects.get_or_create(cve=key)
        if source == "cve":
            row.score, row.scale, row.withdrawn = score, scale, withdrawn
            row.save()
        Citation.objects.create(
            advisory=row,
            source=source,
            reference=ref,
            updated=modified,
            checked=timezone.now(),
            summary=summary,
            digest=fingerprint,
            affected=affected,
        )
    return modified


@transaction.atomic
def publish(source, data):
    feed, _ = Feed.objects.select_for_update().get_or_create(source=source)
    fingerprint = digest(data)
    if feed.digest != fingerprint or source != "kev":
        if source == "kev":
            feed.published = replace_kev(feed, data)
        else:
            if source == "nvd":
                data = data["vulnerabilities"]
                require(isinstance(data, list))
            rows = data if isinstance(data, list) else [data]
            require(0 < len(rows) <= 500)
            latest = max(apply_record(source, row) for row in rows)
            feed.published = max(feed.published, latest) if feed.published else latest
        feed.digest = fingerprint
    feed.checked = feed.succeeded = timezone.now()
    feed.error = ""
    feed.save()
    return Citation.objects.filter(source=source).count()
