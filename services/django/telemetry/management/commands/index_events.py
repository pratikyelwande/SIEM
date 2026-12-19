from datetime import timedelta
from time import sleep

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from network.search import index_capture

from telemetry.models import Delivery
from telemetry.search import Unavailable, index_document

MAX_ATTEMPTS = 5


def deliver():
    # A short lease lets a replacement worker retry after a crash. A stale
    # worker cannot overwrite a newer attempt's state.
    with transaction.atomic():
        item = (
            Delivery.objects.select_for_update(skip_locked=True)
            .filter(state="pending", due__lte=timezone.now())
            .order_by("due", "pk")
            .first()
        )
        if not item:
            return None
        if item.attempts >= MAX_ATTEMPTS:
            item.state = "failed"
            item.error = "lease expired"
            item.save()
            return False
        item.attempts += 1
        item.due = timezone.now() + timedelta(seconds=60)
        item.save(update_fields=["attempts", "due"])
    current = Delivery.objects.filter(
        pk=item.pk, state="pending", attempts=item.attempts
    )
    try:
        index_document(item.document)
        if item.document.get("parser_version") == "network-v1":
            index_capture(item)
    except Unavailable as exc:
        current.update(
            state="failed" if item.attempts >= MAX_ATTEMPTS else "pending",
            error=str(exc),
            due=timezone.now() + timedelta(seconds=2**item.attempts),
        )
        return False
    current.update(state="indexed", error="")
    return True


class Command(BaseCommand):
    help = "Deliver a bounded batch of due events or poll with --watch."

    def add_arguments(self, parser):
        parser.add_argument("--watch", action="store_true")
        parser.add_argument("--retry-failed", action="store_true")

        parser.add_argument(
            "--replay-indexed",
            action="store_true",
            help="Requeue retained receipts after restoring a lost index. Stop other workers first.",
        )

    def handle(self, watch, retry_failed, replay_indexed, **options):
        if replay_indexed:
            Delivery.objects.filter(state="indexed").update(
                state="pending", due=timezone.now(), attempts=0, error=""
            )
        if retry_failed:
            Delivery.objects.filter(state="failed").update(
                state="pending", due=timezone.now(), attempts=0, error=""
            )
        while True:
            sent = errors = 0
            for _ in range(100):
                outcome = deliver()
                if outcome is None:
                    break
                if not outcome:
                    errors += 1
                    break
                sent += 1
            if sent or errors:
                self.stdout.write(f"Indexed {sent}, delivery errors {errors}")
            if not watch:
                if errors:
                    raise CommandError(
                        "Delivery failed. Check OpenSearch and retry queue."
                    )
                return
            if sent < 100:
                sleep(2)
