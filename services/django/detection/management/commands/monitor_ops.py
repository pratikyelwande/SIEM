from time import sleep

from advisories.enrichment import refresh, retry_due
from django.core.management.base import BaseCommand
from django.db import close_old_connections

from detection.models import RuleEvidence
from detection.operations import application, health, service
from detection.worker import deliver


class Command(BaseCommand):
    help = "Process bounded local health, service, application and queued scoring work."

    def add_arguments(self, parser):
        parser.add_argument("--watch", action="store_true")

    def handle(self, watch, **options):
        while True:
            close_old_connections()
            total = 0
            for _ in range(100):
                work = sum((health(), service(), application(), deliver() is not None))
                if not work:
                    break
                total += work
            for key in (
                RuleEvidence.objects.filter(enrichment="pending")
                .order_by("pk")
                .values_list("pk", flat=True)[:100]
            ):
                refresh(key)
            retry_due(limit=5)
            if total or not watch:
                self.stdout.write(f"Processed {total} rule tasks")
            if not watch:
                break
            sleep(2)
