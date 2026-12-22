import json
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from accounts.models import Audit, Membership, User, Workspace
from agents.models import Agent
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from python_agent.lab_helper import Simulator, execute, result
from python_agent.lab_schema import ORIGINAL, PROPOSED

from .models import NetworkChangeRequest as Change
from .models import NetworkChangeRun as Run


class Changes(TestCase):
    def setUp(self):
        self.ws = Workspace.objects.create(name="Lab")
        self.agent = Agent(name="Test", workspace=self.ws)
        self.device = APIClient()
        self.device.credentials(HTTP_AUTHORIZATION="Bearer " + self.agent.issue())
        self.agent.save()
        self.admin = User.objects.create_user("operator@example.org")
        self.member = Membership.objects.create(
            user=self.admin, workspace=self.ws, role="admin"
        )
        self.browser = APIClient()
        self.browser.force_authenticate(self.admin)
        self.proposal = dict(
            request_id=str(uuid4()), backend="simulator", acknowledge=True
        )
        self.path = f"/api/v1/network/agents/{self.agent.pk}/changes/"
        self.base = f"/api/v1/network/changes/{self.proposal['request_id']}/"
        self.approval = str(uuid4())
        self.receipt = str(uuid4())

    def propose(self, **args):
        return self.browser.post(self.path, {**self.proposal, **args}, format="json")

    def cancel(self):
        return self.browser.post(self.base + "cancel/", {}, format="json")

    def decision(self, action, **changes):
        args = {"action": action}
        if action != "inspect":
            args.update(approval_id=self.approval)
        if action == "approve":
            args.update(operator="uid:1000")
        if action in ("start", "abandon", "finish"):
            args.update(receipt=self.receipt, number=1)
        if action == "finish":
            args.update(result=execute(Simulator()))
            args["result"]["elapsed_ms"] = 1
        return self.device.post(
            self.base + "local/", {**args, **changes}, format="json"
        )

    def running(self, **args):
        self.assertEqual(self.propose(**args).status_code, 201)
        self.assertEqual(self.decision("approve").json()["status"], "approved")
        self.assertEqual(self.decision("start").json()["status"], "running")

    def test_policy_bounds_lock_and_dedup(self):
        for item in (
            {"cycles": 0},
            {"cycles": 4},
            {"cycles": True},
            {"interval_seconds": 4},
            {"interval_seconds": 31},
            {"backend": "host"},
            {"interface": "wlan0"},
            {"acknowledge": False},
            {"ip": "1.2.3.4"},
        ):
            self.assertEqual(self.propose(**item).status_code, 400)
        response = self.propose()
        self.assertEqual(response.json()["cycles"], 1)
        self.assertEqual(self.propose().status_code, 200)
        self.assertEqual(self.propose(cycles=2).status_code, 409)
        self.assertEqual(self.propose(request_id=str(uuid4())).status_code, 409)
        self.assertEqual(self.decision("inspect").json()["status"], "requested")
        self.assertEqual(self.decision("start").status_code, 403)
        self.assertEqual(self.cancel().json()["status"], "cancelled")
        self.assertEqual(self.decision("approve").status_code, 409)
        self.assertEqual(self.propose(request_id=str(uuid4())).status_code, 201)
        self.assertTrue(
            Audit.objects.filter(action="lab.cancelled", actor=self.admin).exists()
        )

    def test_two_cycles_with_interval_receipts_export(self):
        self.running(cycles=2)
        self.assertEqual(self.decision("start").status_code, 200)
        self.assertEqual(self.decision("finish").json()["status"], "approved")
        first = Run.objects.get()
        self.assertEqual(self.decision("finish").status_code, 200)
        self.assertEqual(
            self.decision("finish", result=result("timeout")).status_code, 409
        )
        self.receipt = str(uuid4())
        self.assertEqual(self.decision("start", number=2).status_code, 409)
        Run.objects.filter(pk=first.pk).update(
            finished=timezone.now() - timedelta(seconds=6)
        )
        self.assertEqual(self.decision("start", number=2).status_code, 200)
        self.assertEqual(self.decision("finish", number=2).json()["status"], "restored")
        self.assertEqual(Run.objects.count(), 2)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "synthetic.json"
            call_command("export_lab_examples", workspace_id=self.ws.pk, out=path)
            data = json.loads(path.read_text())
            self.assertTrue(data["synthetic"])
            self.assertEqual(len(data["examples"]), 4)
            self.assertEqual({e["group"] for e in data["examples"]}, {1})
            self.assertNotEqual(
                data["examples"][0]["features"], data["examples"][1]["features"]
            )
            self.assertNotIn(str(self.agent.pk), path.read_text())

    def test_cancel_during_run_and_failed_verification(self):
        self.running()
        self.assertEqual(self.cancel().json()["status"], "cancel_requested")
        self.assertEqual(self.decision("finish").json()["status"], "cancelled")
        self.assertEqual(Run.objects.get().rollback, "verified")

    def test_unverified_freezes_even_if_cancelled(self):
        self.running()
        self.cancel()
        self.assertEqual(
            self.decision("finish", result={"success": True}).status_code, 400
        )
        self.assertEqual(
            self.decision(
                "finish", result=result("restore", ORIGINAL, PROPOSED, None)
            ).json()["status"],
            "restore_required",
        )
        self.assertEqual(self.propose(request_id=str(uuid4())).status_code, 409)
        self.assertEqual(Run.objects.get().rollback, "unverified")

    def test_expiry_before_and_after_start(self):
        self.propose()
        Change.objects.update(expires=timezone.now() - timedelta(seconds=10))
        self.assertEqual(self.decision("approve").status_code, 409)
        self.assertEqual(Change.objects.get().status, "expired")
        self.proposal["request_id"] = str(uuid4())
        self.base = f"/api/v1/network/changes/{self.proposal['request_id']}/"
        self.running()
        Change.objects.update(expires=timezone.now() - timedelta(seconds=10))
        self.assertEqual(
            self.browser.get(self.path).json()["results"][0]["status"],
            "restore_required",
        )
        self.assertEqual(self.decision("finish").json()["status"], "expired")
        self.assertEqual(Run.objects.get().rollback, "verified")

    def test_role_loss_foreign_agent_and_revocation(self):
        self.propose()
        self.decision("approve")
        self.member.role = "analyst"
        self.member.save()
        self.assertEqual(self.decision("start").status_code, 409)
        self.assertEqual(self.cancel().status_code, 403)
        self.assertEqual(self.propose().status_code, 403)
        self.assertNotContains(self.browser.get(self.path), ORIGINAL["mac"])
        self.member.delete()
        self.assertEqual(self.browser.get(self.path).status_code, 404)
        self.assertEqual(self.cancel().status_code, 404)
        other = Agent(name="B", workspace=self.ws)
        token = other.issue()
        other.save()
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION="Bearer " + token)
        self.assertEqual(
            client.post(
                self.base + "local/", dict(action="inspect"), format="json"
            ).status_code,
            404,
        )
        self.agent.key_digest = None
        self.agent.save()
        self.assertEqual(self.decision("inspect").status_code, 401)

    def test_failure_not_inferred_from_exit_code(self):
        self.running()
        self.assertEqual(
            self.decision(
                "finish", result=result("", ORIGINAL, ORIGINAL, ORIGINAL)
            ).json()["status"],
            "failed",
        )
        self.assertEqual(Run.objects.get().rollback, "verified")

    def test_lost_start_acknowledgement(self):
        self.running()
        self.assertEqual(self.decision("abandon").json()["status"], "failed")
        self.assertEqual(self.decision("abandon").status_code, 200)
        self.assertEqual(Run.objects.get().rollback, "not_started")

    def test_no_start_received(self):
        self.propose()
        self.decision("approve")
        self.assertEqual(self.decision("abandon").json()["status"], "failed")
        self.assertEqual(self.decision("start").status_code, 409)
        self.assertFalse(Run.objects.exists())
