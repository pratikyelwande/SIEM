from time import sleep

from accounts.models import Audit
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from detection.models import ScoreJob
from detection.worker import deliver


@transaction.atomic
def retry_batch():
    failed = list(
        ScoreJob.objects.filter(state="failed")
        .select_related("stream__agent")
        .select_for_update(skip_locked=True, of=("self",))
        .order_by("due", "pk")[:100]
    )
    if not failed:
        return
    ScoreJob.objects.filter(pk__in=[job.pk for job in failed]).update(
        state="pending", attempts=0, lease=None, due=timezone.now(), error=""
    )
    Audit.objects.bulk_create(
        [
            Audit(
                workspace_id=job.stream.agent.workspace_id,
                action="scoring.cli_requeue",
                actor=None,
                target=str(job.pk),
            )
            for job in failed
        ]
    )


class Command(BaseCommand):
    help = "Process up to 100 score jobs, or poll with --watch."

    def add_arguments(self, parser):
        parser.add_argument("--watch", action="store_true")
        parser.add_argument("--retry-failed", action="store_true")

    def handle(self, watch, retry_failed, **options):
        if retry_failed:
            retry_batch()
        while True:
            done = failed = waiting = 0
            for _ in range(100):
                outcome = deliver()
                if outcome is None:
                    break
                if outcome == "waiting":
                    waiting += 1
                elif outcome:
                    done += 1
                else:
                    failed += 1
            if done or failed or waiting:
                self.stdout.write(f"Scored {done}, waiting {waiting}, errors {failed}")
            if not watch:
                if failed:
                    raise CommandError(
                        "Scoring errors. Inspect scoring jobs before retrying."
                    )
                return
            if done < 100:
                sleep(2)
