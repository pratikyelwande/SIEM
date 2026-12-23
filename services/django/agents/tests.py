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
            dict(delivery=dict(queued=1001, previous="failed")),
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

    def test_rule_worker_interval_gap_cooldown_and_roles(self):
        from detection.operations import health
        from incidents.models import Alert

        path = self.base + self.pk + "/monitor/"
        settings = dict(interval=60, cpu=80, memory=90, duration=5)
        self.assertEqual(
            self.client.post(path, settings, format="json").status_code, 200
        )
        origin = timezone.now() - timedelta(hours=3)

        def run(minute, cpu=15, ram=10, interval=60):
            from django.core.cache import cache

            cache.clear()  # Replay spaced observations without advancing wall time.
            doc = dict(
                self.doc,
                id=str(uuid4()),
                observed=(origin + timedelta(minutes=minute)).isoformat(),
                cpu=cpu,
                memory=ram,
                router=None,
            )
            response = self.key.post(self.url + "samples/", doc, format="json")
            self.assertEqual(response.json()["interval"], interval)
            self.assertEqual(
                self.key.post(self.url + "samples/", doc, format="json").status_code,
                200,
            )
            self.assertTrue(health())
            self.assertFalse(health())

        for i in range(7):
            run(i)
        self.assertFalse(Alert.objects.exists())
        run(7, cpu=52)
        self.assertEqual(Alert.objects.get().detection.stream.detector, "cpu_spike")
        for i in [10, 11, 12, 19, 20, 21, 22, 23]:
            run(i, 91)
        self.assertEqual(Alert.objects.count(), 1)
        run(24, 91)
        run(25, 91)
        self.assertEqual(Alert.objects.count(), 2)
        self.assertEqual(self.client.get(path).json()["outcome"], "cooldown")
        self.assertTrue(HealthSample.objects.filter(protected=True).exists())
        self.client.post(path, dict(settings, interval=300), format="json")
        run(40, ram=96, interval=300)
        run(45, ram=96, interval=300)
        self.assertEqual(
            Alert.objects.filter(
                detection__stream__detector="memory_sustained"
            ).count(),
            1,
        )
        self.assertEqual(
            self.client.post(
                path, dict(settings, interval=1), format="json"
            ).status_code,
            400,
        )
        self.member.role = "analyst"
        self.member.save()
        self.assertEqual(
            self.client.post(path, settings, format="json").status_code, 403
        )
        self.member.delete()
        self.assertEqual(self.client.get(path).status_code, 404)

    def test_maintenance_interrupts_window(self):
        from detection.operations import health

        path = self.base + self.pk + "/monitor/"
        self.client.post(
            path,
            dict(interval=60, cpu=80, memory=90, duration=1, maintenance=20),
            format="json",
        )
        self.assertEqual(
            self.post(
                observed=timezone.now().isoformat(), router=None, cpu=95
            ).status_code,
            202,
        )
        health()
        self.assertEqual(self.client.get(path).json()["outcome"], "maintenance")

    def test_application_signal_is_not_proof(self):
        from detection.models import RuleEvidence
        from detection.operations import application

        event = dict(
            event_id=str(uuid4()),
            schema_version="1",
            source="linux.app",
            parser_version="v1",
            message="discard this",
            severity="warning",
            event_type="app.sql_signal",
            attributes={},
            observed_at_utc=timezone.now().isoformat(),
        )
        for _ in range(2):
            self.key.post(
                "/api/v1/events/batch/",
                dict(agent_id=self.pk, events=[event]),
                format="json",
            )
        self.assertTrue(application())
        self.assertFalse(application())
        record = RuleEvidence.objects.get()
        self.assertEqual(record.enrichment, "insufficient_evidence")
        self.assertEqual(record.facts["impact"], "unknown")
        self.assertNotIn("discard", str(record.job.last.document))

    def test_reviewed_reference_requires_normal_history_and_explicit_pin(self):
        import json
        from io import StringIO

        from detection.operations import health
        from django.core.management import CommandError
        from django.db.models import F
        from incidents.models import Alert

        from .models import BaselineReview, Monitor
        from .monitor import snapshot

        policy = Monitor.objects.create(agent_id=self.pk, interval=300)
        end = timezone.now() - timedelta(minutes=10)
        start = end - timedelta(days=2)

        def review(**opts):
            output = StringIO()
            call_command(
                "review_baseline",
                workspace_id=self.ws.pk,
                agent_id=self.pk,
                start=start,
                end=end,
                stdout=output,
                **opts,
            )
            return output.getvalue()

        with self.assertRaises(CommandError):
            review()
        HealthSample.objects.bulk_create(
            [
                HealthSample(
                    agent_id=self.pk,
                    sample_id=uuid4(),
                    observed=start + timedelta(minutes=i * 5),
                    data={"cpu": 8, "memory": 40},
                    policy=snapshot(policy, start),
                    outcome="normal",
                )
                for i in range(577)
            ]
        )
        HealthSample.objects.update(received=F("observed"))
        version = json.loads(review())["version"]
        self.assertFalse(BaselineReview.objects.exists())
        with self.assertRaises(CommandError):
            review(approve="0" * 64)
        HealthSample.objects.filter(observed=end).update(outcome="maintenance")
        with self.assertRaises(CommandError):
            review(approve=version)
        HealthSample.objects.filter(observed=end).update(outcome="normal")
        review(approve=version)
        self.assertEqual(BaselineReview.objects.get().pk, version)
        HealthSample.objects.create(
            agent_id=self.pk,
            sample_id=uuid4(),
            observed=timezone.now(),
            data={"cpu": 38, "memory": 40},
            outcome="pending",
            policy=snapshot(policy, end),
        )
        self.assertTrue(health())
        self.assertIn("reviewed median", Alert.objects.get().detection.rationale)
        review(withdraw=version)
        policy.refresh_from_db()
        self.assertFalse(policy.baseline)
        with self.assertRaises(CommandError):
            review()

    def test_monitor_reports_only_observed_endpoint_backlog(self):
        path = self.base + self.pk + "/monitor/"
        self.assertIsNone(self.client.get(path).json()["endpoint_queue"])
        queue = dict(queued=4, previous="failed")
        self.assertEqual(self.post(delivery=queue).status_code, 202)
        self.assertEqual(self.client.get(path).json()["endpoint_queue"], queue)
