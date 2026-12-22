from uuid import uuid4

from accounts.models import Audit, Workspace
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from learning.models import Demo
from ml.triage import MAX_ROWS


class Command(BaseCommand):
    help = "Create an isolated synthetic workspace or append 20 generated examples to a demo."

    def add_arguments(self, parser):
        parser.add_argument("--extend", type=int)

    @transaction.atomic
    def handle(self, extend, **kwargs):
        if extend is None:
            workspace = Workspace.objects.create(name="Synthetic-" + uuid4().hex[:12])
            demo = Demo.objects.create(workspace=workspace)
        else:
            demo = Demo.objects.select_for_update().filter(workspace_id=extend).first()
            if not demo or demo.size + 20 > MAX_ROWS:
                raise CommandError(
                    "Expected an existing synthetic workspace with capacity."
                )
            demo.size += 20
            demo.save()
        Audit.objects.create(
            workspace=demo.workspace, action="training.fixture", target=str(demo.size)
        )
        self.stdout.write(f"{demo.workspace.pk} {demo.workspace.name} {demo.size}")
