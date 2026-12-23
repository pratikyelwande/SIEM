from datetime import timedelta

from accounts.models import Audit, Workspace
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from agents.models import HealthSample


class Command(BaseCommand):
    help = (
        "Preview workspace health retention. Use --apply to remove one bounded batch."
    )

    def add_arguments(self, parser):
        parser.add_argument("--workspace-id", type=int, required=True)
        parser.add_argument("--days", type=int, default=30)
        parser.add_argument("--apply", action="store_true")

    @transaction.atomic
    def handle(self, workspace_id, days, apply, **options):
        if (
            not 7 <= days <= 365
            or not Workspace.objects.filter(pk=workspace_id).exists()
        ):
            raise CommandError("Choose an existing workspace and 7 to 365 days.")
        rows = HealthSample.objects.filter(
            agent__workspace_id=workspace_id,
            received__lt=timezone.now() - timedelta(days=days),
            protected=False,
        )
        if not apply:
            self.stdout.write(f"{rows.count()} expired health samples. Preview only.")
            return
        ids = list(rows.order_by("received", "pk").values_list("pk", flat=True)[:5000])
        count, _ = rows.filter(pk__in=ids).delete()
        Audit.objects.create(
            workspace_id=workspace_id,
            action="health.prune",
            target=f"{count} samples over {days} days",
        )
        self.stdout.write(f"Removed {count} expired health samples.")
