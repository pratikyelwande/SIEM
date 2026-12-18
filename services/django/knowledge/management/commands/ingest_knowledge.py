from accounts.models import Audit, Workspace
from detection.scoring import Unavailable as ServiceUnavailable
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from telemetry.search import Unavailable

from knowledge.library import ENCODER, publish
from knowledge.models import Collection


class Command(BaseCommand):
    help = "Publish the reviewed local knowledge catalog to a workspace, or disable its snapshot."

    def add_arguments(self, parser):
        parser.add_argument("--workspace-id", type=int, required=True)
        parser.add_argument("--disable", action="store_true")

    def handle(self, workspace_id, disable, **kwargs):
        if not Workspace.objects.filter(pk=workspace_id).exists():
            raise CommandError("Unknown workspace")

        def audit(action):
            Audit.objects.create(
                workspace_id=workspace_id,
                actor=None,
                action="knowledge." + action,
                target=str(workspace_id),
            )

        try:
            pins = {} if disable else publish(workspace_id)
        except (
            Unavailable,
            ServiceUnavailable,
            KeyError,
            TypeError,
            ValueError,
            OSError,
            AttributeError,
        ) as exc:
            audit("failed")
            raise CommandError(
                "Knowledge publication failed. Check mapping, model and service health."
            ) from exc
        with transaction.atomic():
            Workspace.objects.select_for_update().get(pk=workspace_id)
            Collection.objects.update_or_create(
                workspace_id=workspace_id, defaults=dict(encoder=ENCODER, pins=pins)
            )
            audit("disabled" if disable else "published")
        self.stdout.write(f"Workspace {workspace_id}, active sections {len(pins)}")
