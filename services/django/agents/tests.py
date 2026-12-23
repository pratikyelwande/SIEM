from datetime import timedelta
from uuid import uuid4

from accounts.models import Membership, User, Workspace
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from telemetry.models import Delivery

from .models import HealthSample


class HostTests(TestCase):
    def setUp(self):
        self.ws = Workspace.objects.create(name="Lab")
        self.user = User.objects.create_user("admin@example.org")
        self.member = Membership.objects.create(
            workspace=self.ws, user=self.user, role="admin"
        )
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.base = "/api/v1/agents/"
        self.register = dict(
            workspace_id=self.ws.pk,
            name="Server",
            kind="aws",
            endpoint="test.example.org",
        )
        result = self.client.post(
            self.base + "register/", self.register, format="json"
        ).json()
        self.pk = result["agent"]["id"]
        self.url = self.base + self.pk + "/health/"
        self.key = APIClient()
        self.key.credentials(HTTP_AUTHORIZATION="Bearer " + result["token"])
        stamp = timezone.now().isoformat()
        self.doc = dict(
            id=str(uuid4()),
            observed=stamp,
            cpu=10,
            memory=20,
            disk=30,
            memory_bytes=1000,
            processes=5,
            running=1,
            connections=None,
            interface="wifi0",
            link="up",
            gateways=["10.0.0.1"],
            signal_dbm=-60,
            rx_bytes=90,
            tx_bytes=5,
            connectivity="disabled",
            latency_ms=None,
            router=dict(interface="wifi0", observed=stamp, devices=["Test device"]),
        )

    def post(self, **changes):
        return self.key.post(
            self.url + "samples/", dict(self.doc, **changes), format="json"
        )

    def test_health_scope_idempotency_and_redaction(self):
        self.assertEqual(self.client.get(self.url).json()["heartbeat"], "never")
        self.assertEqual(self.post().status_code, 202)
        self.assertEqual(self.post().status_code, 200)
        self.assertEqual(self.post(cpu=11).status_code, 409)
        self.assertEqual(
            self.key.post(
                self.base + str(uuid4()) + "/health/samples/", self.doc, format="json"
            ).status_code,
            403,
        )
        data = self.client.get(self.url).json()
        self.assertEqual(data["daily"][-1]["samples"], 1)
        self.assertEqual(data["heartbeat"], "recent")
        self.assertEqual(data["agent"]["endpoint"], "test.example.org")
        self.member.role = "analyst"
        self.member.save()
        for path in (self.url, self.base):
            for private in ("10.0.0.1", "Test device", "test.example.org"):
                self.assertNotContains(self.client.get(path), private)
        self.member.delete()
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_validation_and_retention(self):
        self.assertEqual(
            self.client.post(
                self.base + "register/",
                dict(self.register, endpoint="https://wrong"),
                format="json",
            ).status_code,
            400,
        )
        for changes in (
            dict(cpu=101),
            dict(running=10),
            dict(payload="no"),
            dict(latency_ms=2),
        ):
            self.assertEqual(self.post(**changes).status_code, 400)
        self.post()
        HealthSample.objects.update(received=timezone.now() - timedelta(days=35))
        call_command("prune_health", workspace_id=self.ws.pk)
        self.assertEqual(HealthSample.objects.count(), 1)
        call_command("prune_health", workspace_id=self.ws.pk, apply=True)
        self.assertFalse(HealthSample.objects.exists())

    def test_service_event_cannot_create_auth_alert(self):
        event = dict(
            event_id=str(uuid4()),
            schema_version="1",
            source="linux.app",
            parser_version="v1",
            message="unsafe",
            severity="warning",
            event_type="auth.failure",
            attributes={},
            observed_at_utc=timezone.now().isoformat(),
        )
        self.assertEqual(
            self.key.post(
                "/api/v1/events/batch/",
                dict(agent_id=self.pk, events=[event]),
                format="json",
            ).status_code,
            202,
        )
        doc = Delivery.objects.get().document
        self.assertEqual(doc["event_type"], "linux.app.entry")
        self.assertNotIn("unsafe", str(doc))
        self.assertEqual(self.client.get(self.url).json()["daily"][-1]["events"], 1)

    def test_explicit_host_honors_membership(self):
        path = self.base + "host/"
        with self.settings(SIEM_HOST_AGENT_ID=None):
            self.assertIsNone(self.client.get(path).json()["agent"])
        with self.settings(SIEM_HOST_AGENT_ID=self.pk):
            self.assertEqual(self.client.get(path).json()["agent"]["id"], self.pk)
            self.member.delete()
            self.assertIsNone(self.client.get(path).json()["agent"])
