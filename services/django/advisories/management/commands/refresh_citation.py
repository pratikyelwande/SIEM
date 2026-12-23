"""Explicit public metadata refresh. Never use addresses, device names or raw logs."""

import json
import re
from datetime import timedelta
from http.client import HTTPException
from urllib.parse import quote
from urllib.request import Request, build_opener

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from advisories.feeds import (
    MAX_BYTES,
    REFERENCE,
    NoRedirect,
    cve_id,
    publish,
    unique_fields,
)
from advisories.models import Citation, Feed, PackageStatus

CPE_RE = re.compile(r"^cpe:2\.3:[aho]:[a-zA-Z0-9._:/~*-]{1,120}$")
PKG_RE = re.compile(r"^[a-zA-Z0-9._@/-]{1,80}$")
VER_RE = re.compile(r"^[a-zA-Z0-9._+~:-]{1,48}$")


class Command(BaseCommand):
    help = "Refresh a known public citation, CPE, or package query. Offline by default."

    def add_arguments(self, parser):
        parser.add_argument("--source", choices=("osv", "nvd"), required=True)
        parser.add_argument("--workspace-id", type=int, required=True)
        parser.add_argument("--cve")
        parser.add_argument("--cpe")
        parser.add_argument("--package")
        parser.add_argument("--pkg-version")
        parser.add_argument("--ecosystem", default="")
        parser.add_argument("--allow-public-refresh", action="store_true")

    def handle(
        self,
        workspace_id,
        source,
        cve,
        cpe,
        package,
        pkg_version,
        ecosystem,
        allow_public_refresh,
        **options,
    ):
        if not allow_public_refresh:
            raise CommandError(
                "Requires public refresh consent (--allow-public-refresh)."
            )
        request = None
        ref = None
        if source == "nvd" and cpe:
            if not CPE_RE.fullmatch(cpe):
                raise CommandError("Invalid CPE 2.3 identifier.")
            url = "https://services.nvd.nist.gov/rest/json/cves/2.0?cpeName=" + quote(
                cpe, safe=""
            )
        elif source == "osv" and package and pkg_version:
            if (
                not PKG_RE.fullmatch(package)
                or not VER_RE.fullmatch(pkg_version)
                or (ecosystem and not PKG_RE.fullmatch(ecosystem))
            ):
                raise CommandError("Invalid package identifier or version.")
            payload = {"package": {"name": package}, "version": pkg_version}
            if ecosystem:
                payload["package"]["ecosystem"] = ecosystem
            url = "https://api.osv.dev/v1/query"
            request = Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
        else:
            if not cve:
                raise CommandError(
                    "Provide --cve, --cpe (NVD), or --package/--pkg-version (OSV)."
                )
            try:
                cve_id(cve)
            except (TypeError, ValueError):
                raise CommandError("Invalid public identifier.") from None
            if not PackageStatus.objects.filter(
                review__agent__workspace_id=workspace_id, advisory_id=cve
            ).exists():
                raise CommandError(
                    "Requires public refresh consent and a reviewed vendor assessment."
                )
            if source == "nvd":
                url = "https://services.nvd.nist.gov/rest/json/cves/2.0?cveIds=" + cve
            else:
                ref = (
                    Citation.objects.filter(source="osv", advisory_id=cve)
                    .order_by("-updated")
                    .values_list("reference", flat=True)
                    .first()
                )
                if not ref or not re.fullmatch(REFERENCE, ref):
                    raise CommandError("Import a reviewed OSV reference first.")
                url = "https://api.osv.dev/v1/vulns/" + ref
        with transaction.atomic():
            feed, _ = Feed.objects.select_for_update().get_or_create(source=source)
            now = timezone.now()
            if feed.checked and now - feed.checked < timedelta(
                seconds=60 if feed.error else 8
            ):
                raise CommandError("Provider cooldown. Retry later.")
            feed.checked = now
            feed.save()
        try:
            with build_opener(NoRedirect).open(request or url, timeout=8) as response:
                raw = response.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise ValueError
            data = json.loads(raw, object_pairs_hook=unique_fields)
            if source == "nvd":
                if cpe:
                    if not isinstance(data.get("vulnerabilities"), list):
                        raise ValueError
                else:
                    (item,) = data["vulnerabilities"]
                    if item["cve"]["id"] != cve:
                        raise ValueError
            elif package and pkg_version:
                vulns = data.get("vulns") or []
                if not isinstance(vulns, list):
                    raise ValueError
                data = [v for v in vulns if isinstance(v, dict) and v.get("id")][:500]
                if not data:
                    Feed.objects.filter(pk=source).update(
                        succeeded=timezone.now(), error=""
                    )
                    return
            elif data["id"] != ref or cve not in [ref, *data.get("aliases", [])]:
                raise ValueError
            publish(source, data)
        except (
            OSError,
            HTTPException,
            ValueError,
            TypeError,
            KeyError,
            AttributeError,
            IndexError,
            OverflowError,
            RecursionError,
        ):
            Feed.objects.filter(pk=source).update(
                error="Provider unavailable or response invalid."
            )
            raise CommandError(
                "Cached records retained. Retry after the cooldown."
            ) from None
