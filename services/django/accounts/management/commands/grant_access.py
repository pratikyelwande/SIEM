from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import Audit, Membership, User, Workspace


class Command(BaseCommand):
    help = "Local operator only. Assign an existing user to a workspace."

    def add_arguments(self, parser):
        parser.add_argument("email")
        parser.add_argument("workspace")
        parser.add_argument("role", choices=Membership.Role.values)

    @transaction.atomic
    def handle(self, email, workspace, role, **kwargs):
        user = User.objects.filter(email=email.strip().lower()).first()
        if not user or not 0 < len(workspace.strip()) <= 100:
            raise CommandError("Check account and workspace name.")
        scope, _ = Workspace.objects.get_or_create(name=workspace.strip())
        Membership.objects.update_or_create(
            user=user, workspace=scope, defaults={"role": role}
        )
        Audit.objects.create(
            actor=None,
            workspace=scope,
            action=f"local.grant.{role}",
            target=str(user.pk),
        )
        self.stdout.write(f"Workspace {scope.pk}, user {user.pk}, role {role}")
