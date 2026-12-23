"""Explicit public metadata refresh. Never use addresses or raw inventory as queries."""

import json
import re
from datetime import timedelta
from http.client import HTTPException
from urllib.request import build_opener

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


class Command(BaseCommand):
    help = "Refresh a known public citation for an existing vendor assessment. Offline by default."

    def add_arguments(self, parser):
        parser.add_argument("--source", choices=("osv", "nvd"), required=True)
        parser.add_argument("--workspace-id", type=int, required=True)
        parser.add_argument("--cve", required=True)
        parser.add_argument("--allow-public-refresh", action="store_true")

    def handle(self, workspace_id, source, cve, allow_public_refresh, **options):
        try:
            cve_id(cve)
        except (TypeError, ValueError):
            raise CommandError("Invalid public identifier.") from None
        if (
            not allow_public_refresh
            or not PackageStatus.objects.filter(
                review__agent__workspace_id=workspace_id, advisory_id=cve
            ).exists()
        ):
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
            with build_opener(NoRedirect).open(url, timeout=8) as response:
                raw = response.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise ValueError
            data = json.loads(raw, object_pairs_hook=unique_fields)
            if source == "nvd":
                (item,) = data["vulnerabilities"]
                if item["cve"]["id"] != cve:
                    raise ValueError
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
