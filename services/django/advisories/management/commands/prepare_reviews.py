import json
import os
from pathlib import Path

from accounts.models import Audit, Workspace
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from advisories.training import prepare


class Command(BaseCommand):
    help = "Prepare a private triage dataset for one workspace. No automatic training."

    def add_arguments(self, parser):
        parser.add_argument("--workspace-id", required=True, type=int)
        parser.add_argument("--out", required=True, type=Path)

    def handle(self, workspace_id, out, **options):
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            if not Workspace.objects.filter(pk=workspace_id).exists():
                raise CommandError("Workspace unavailable.")
            data = prepare(workspace_id)
            meta = data["manifest"]
            if not meta["eligible"]:
                raise CommandError(
                    "No eligible human-reviewed incidents. No file created."
                )
            if meta["truncated"]:
                raise CommandError(
                    "Export exceeds the review limit. No partial snapshot created."
                )
            Audit.objects.create(
                workspace_id=workspace_id,
                action="training.export_requested",
                target=meta["sha256"],
            )
        try:
            with os.fdopen(
                os.open(out, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w"
            ) as dest:
                json.dump(data, dest, sort_keys=True, allow_nan=False)
        except OSError as exc:
            raise CommandError(
                "Cannot write a new private export. Check the output path."
            ) from exc
        Audit.objects.create(
            workspace_id=workspace_id, action="training.exported", target=meta["sha256"]
        )
        self.stdout.write(
            f"Prepared {meta['eligible']} reviewed examples. No training performed."
        )
