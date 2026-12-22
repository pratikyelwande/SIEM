import time

from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections

from learning.worker import work


class Command(BaseCommand):
    help = "Evaluate one queued or due training job, or poll continuously on one CPU."

    def add_arguments(self, parser):
        parser.add_argument("--watch", action="store_true")

    def handle(self, watch, **kwargs):
        while True:
            close_old_connections()
            try:
                job = work()
            except BlockingIOError as exc:
                raise CommandError("A training worker already holds the lock.") from exc
            except (OSError, ValueError, KeyError) as exc:
                raise CommandError(
                    "Check private training directory and worker settings."
                ) from exc
            if job:
                self.stdout.write(f"{job.pk} {job.status} {job.reason}")
            if not watch:
                if job and job.status == "failed":
                    raise CommandError("Training failed. Check the run history.")
                return
            time.sleep(2 if job else 15)
