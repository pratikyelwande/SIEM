from detection.models import RuleEvidence
from django.core.management.base import BaseCommand, CommandError

from advisories.enrichment import refresh


class Command(BaseCommand):
    help = "Refresh up to 100 local vendor decisions, after feed or review changes."

    def add_arguments(self, parser):
        parser.add_argument("--workspace-id", type=int, required=True)
        parser.add_argument("--after", type=int, default=0)

    def handle(self, workspace_id, after, **options):
        if workspace_id <= 0 or after < 0:
            raise CommandError("Invalid scope")
        keys = (
            RuleEvidence.objects.filter(
                pk__gt=after,
                job__stream__agent__workspace_id=workspace_id,
                finding__after__asset__workspace_id=workspace_id,
                finding__before__asset__workspace_id=workspace_id,
            )
            .order_by("pk")
            .values_list("pk", flat=True)[:100]
        )
        for key in keys:
            refresh(key)
        self.stdout.write(
            f"Checked {len(keys)} findings. Last key {keys[len(keys) - 1] if keys else after}."
        )
