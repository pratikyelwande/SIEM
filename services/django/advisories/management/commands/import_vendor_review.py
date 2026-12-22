from pathlib import Path

from agents.models import Agent
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from advisories.feeds import read_json
from advisories.reviews import record


class Command(BaseCommand):
    help = "Import a full, reviewed package inventory snapshot from a local operator."

    def add_arguments(self, parser):
        parser.add_argument("--file", required=True, type=Path)
        parser.add_argument("--workspace-id", required=True, type=int)

    def handle(self, workspace_id, file, **options):
        try:
            review = record(workspace_id, read_json(file))
        except (
            OSError,
            ValueError,
            TypeError,
            Agent.DoesNotExist,
            ValidationError,
            RecursionError,
            OverflowError,
        ) as exc:
            raise CommandError(
                "Check workspace, agent, inventory, version, advisory and review evidence."
            ) from exc
        self.stdout.write(
            f"Review {review.pk} verified. {review.packages.count()} package assessments."
        )
