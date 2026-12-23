from http.client import HTTPException
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import DataError
from django.utils import timezone

from advisories.feeds import fetch_kev, publish, read_json
from advisories.models import Feed


class Command(BaseCommand):
    help = "Sync the public CISA KEV mirror or import a reviewed KEV, CVE 5 or OSV JSON file."

    def add_arguments(self, parser):
        parser.add_argument(
            "--source", required=True, choices=["kev", "cve", "osv", "nvd"]
        )
        parser.add_argument("--file", type=Path)

    def handle(self, source, file, **options):
        if source != "kev" and not file:
            raise CommandError("CVE, NVD and OSV imports require a local --file.")
        try:
            count = publish(source, read_json(file) if file else fetch_kev())
        except (
            OSError,
            HTTPException,
            DataError,
            ValueError,
            TypeError,
            KeyError,
            AttributeError,
            IndexError,
            OverflowError,
            RecursionError,
        ) as exc:
            Feed.objects.update_or_create(
                source=source,
                defaults={
                    "checked": timezone.now(),
                    "error": "Sync failed. Check source, format and revision.",
                },
            )
            raise CommandError("Sync failed. No new advisory data published.") from exc
        self.stdout.write(f"{source} verified. {count} catalog citations.")
