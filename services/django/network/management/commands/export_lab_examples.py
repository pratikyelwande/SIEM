"""A separate, clearly synthetic dataset for pipeline tests only."""

import json
import os
from pathlib import Path

from accounts.models import Audit
from django.core.management.base import BaseCommand, CommandError

from network.models import NetworkChangeRun


class Command(BaseCommand):
    help = "Export verified simulated identity transitions. No operational labels."

    def add_arguments(self, parser):
        parser.add_argument("--workspace-id", required=True, type=int)
        parser.add_argument("--out", required=True, type=Path)

    def handle(self, workspace_id, out, **options):
        runs = list(
            NetworkChangeRun.objects.filter(
                request__agent__workspace_id=workspace_id,
                request__backend="simulator",
                request__status="restored",
                status="restored",
                rollback="verified",
            ).order_by("started", "pk")[:5001]
        )
        if not 0 < len(runs) <= 5000:
            raise CommandError("Expected 1 to 5000 completed simulator cycles.")
        groups = {}
        examples = []
        for run in runs:
            result = run.result
            for old, new, label in (
                ("before", "observed", "managed_change"),
                ("observed", "after", "restoration"),
            ):
                features = {
                    k + "_changed": int(result[old][k] != result[new][k])
                    for k in ("address", "mac", "mode")
                }
                features["prior_matches_baseline"] = int(
                    result[old] == result["before"]
                )
                examples.append(
                    dict(
                        group=groups.setdefault(run.request_id, len(groups) + 1),
                        features=features,
                        label=label,
                    )
                )
        try:
            with os.fdopen(
                os.open(out, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w"
            ) as f:
                json.dump(dict(schema="lab-v1", synthetic=True, examples=examples), f)
        except OSError as exc:
            raise CommandError("Use a new private export path.") from exc
        Audit.objects.create(
            workspace_id=workspace_id,
            action="lab.synthetic_export",
            target=str(len(examples)),
        )
        self.stdout.write(f"Exported {len(examples)} synthetic test transitions.")
