"""Explicit, audited retention for unreferenced Phase 12 records."""

from datetime import timedelta

from accounts.models import Audit, Workspace
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Exists, OuterRef, Q
from django.utils import timezone

from network.models import (
    LabAsset,
    MaintenanceWindow,
    NetworkInterface,
    Schedule,
    ServiceReport,
)


class Command(BaseCommand):
    help = "Dry-run by default. Protect snapshots, findings, executed runs and linked records."

    def add_arguments(self, parser):
        parser.add_argument("--workspace-id", required=True, type=int)
        parser.add_argument("--days", required=True, type=int)
        parser.add_argument("--apply", action="store_true")

    @transaction.atomic
    def handle(self, workspace_id, days, apply, **kwargs):
        if (
            not 1 <= days <= 3650
            or not Workspace.objects.filter(pk=workspace_id).exists()
        ):
            raise CommandError("Choose an existing workspace and 1 to 3650 days.")
        cutoff = timezone.now() - timedelta(days=days)
        # Remove only an expired prefix. Deleting a middle report can invent a comparison.
        older = ServiceReport.objects.filter(
            asset_id=OuterRef("asset_id"), reported__lt=OuterRef("reported")
        ).filter(
            Q(imported__gte=cutoff)
            | Q(findings__isnull=False)
            | Q(prior_findings__isnull=False)
        )
        newer = ServiceReport.objects.filter(
            asset_id=OuterRef("asset_id"), reported__gt=OuterRef("reported")
        )
        reports = (
            ServiceReport.objects.filter(
                asset__workspace_id=workspace_id,
                imported__lt=cutoff,
                prior_findings__isnull=True,
                findings__isnull=True,
            )
            .filter(~Exists(older), Exists(newer[1:2]))
            .order_by("reported", "id")
        )
        windows = MaintenanceWindow.objects.filter(
            interface__agent__workspace_id=workspace_id,
            end__lt=cutoff,
            matches__isnull=True,
        ).order_by("end")
        schedules = (
            Schedule.objects.filter(
                interface__agent__workspace_id=workspace_id,
                cancelled__lt=cutoff,
                approved=None,
            )
            .exclude(runs__started__isnull=False)
            .order_by("cancelled")
        )

        def batch(q):
            return list(q.values_list("pk", flat=True)[:100])

        r, w, s = batch(reports), batch(windows), batch(schedules)
        text = f"{len(r)} reports, {len(w)} windows, {len(s)} schedules"
        if not apply:
            self.stdout.write("Preview only · " + text)
            return
        # Serialize against ingestion, approvals and imports and re-check eligibility.
        list(
            NetworkInterface.objects.select_for_update()
            .filter(maintenancewindow__in=w)
            .order_by("pk")
            .values_list("pk", flat=True)
        )
        list(
            LabAsset.objects.select_for_update()
            .filter(reports__in=r)
            .order_by("pk")
            .values_list("pk", flat=True)
        )
        for query, keys in [(reports, r), (windows, w), (schedules, s)]:
            if set(batch(query.filter(pk__in=keys))) != set(keys):
                raise CommandError("Retention scope changed. Preview again.")
            query.filter(pk__in=keys).delete()
        Audit.objects.create(
            workspace_id=workspace_id, action="network.prune", target=f"{days}d {text}"
        )
        self.stdout.write("Removed " + text)
