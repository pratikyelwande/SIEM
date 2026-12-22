from datetime import timedelta
from uuid import uuid4

from accounts.models import Audit, Membership, User, Workspace
from agents.models import Agent
from detection.models import ScoreJob, Stream
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from telemetry.models import Delivery

from .models import Alert, Incident


class OverviewTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user("test@example.org", name="Reviewer")
        self.client.force_authenticate(self.user)
        self.space = Workspace.objects.create(name="Operations")
        self.other = Workspace.objects.create(name="Private")
        self.member = Membership.objects.create(
            workspace=self.space, user=self.user, role="analyst"
        )
        self.root = f"/api/v1/workspaces/{self.space.pk}/"
        self.now = timezone.now()

    def seed(self, space, name):
        agent = Agent.objects.create(
            workspace=space, name=name, key_digest=str(uuid4()), last_seen=self.now
        )
        stream = Stream.objects.create(
            agent=agent, source="fixture", detector="auth_failures"
        )
        case = Incident.objects.create(stream=stream, severity="high", bucket=self.now)
        for i in range(7):
            at = self.now - timedelta(days=2 if i == 6 else 0)
            item = Delivery.objects.create(
                agent=agent,
                event_id=uuid4(),
                document=dict(
                    ingested_at_utc=at.isoformat(), source="fixture", message="hidden"
                ),
            )
            job = ScoreJob.objects.create(
                stream=stream,
                last=item,
                event_ids=[],
                observed=at,
                feature_version="v1",
                state="complete",
                score=1,
                threshold=1,
                scored_at=at,
            )
            alert = Alert.objects.create(incident=case, detection=job)
            Alert.objects.filter(pk=alert.pk).update(created=at)

    def test_scope_ranges_and_query_budget(self):
        self.seed(self.space, "Endpoint")
        self.seed(self.other, "Secret")
        Agent.objects.create(workspace=self.space, name="Revoked", last_seen=self.now)
        Agent.objects.create(workspace=self.space, name="Waiting", key_digest="waiting")
        with self.assertNumQueries(8):
            result = self.client.get(self.root + "overview/")
        self.assertEqual(result.status_code, 200)
        self.assertIn("no-store", result["Cache-Control"])
        data = result.json()
        self.assertTrue(data["includes_fixtures"])
        self.assertEqual(data["agents"], dict(enrolled=2, recent=1, never=1))
        self.assertEqual(data["incidents"]["total"], 1)
        self.assertEqual(data["scoring"]["complete"], 7)
        self.assertEqual(len(data["series"]), 24)
        self.assertEqual(len(data["recent"]), 5)
        self.assertNotIn("Secret", str(data))
        self.assertNotIn("hidden", str(data))
        week = self.client.get(self.root + "overview/?period=week").json()
        self.assertEqual(len(week["series"]), 7)
        for field in ("events", "alerts", "fixtures"):
            self.assertEqual(sum(b[field] for b in data["series"]), 6)
            self.assertEqual(sum(b[field] for b in week["series"]), 7)

    def test_empty_and_denied(self):
        self.seed(self.other, "Secret")
        data = self.client.get(self.root + "overview/").json()
        self.assertFalse(data["includes_fixtures"])
        self.assertEqual(data["recent"], [])
        self.assertEqual(data["agents"]["enrolled"], 0)
        self.assertEqual(
            self.client.get(self.root + "overview/?period=year").status_code, 400
        )
        self.assertEqual(
            self.client.get(
                f"/api/v1/workspaces/{self.other.pk}/overview/"
            ).status_code,
            404,
        )
        self.client.force_authenticate(None)
        for path in ("overview/", "audit/"):
            self.assertEqual(self.client.get(self.root + path).status_code, 401)

    def test_admin_audit_history(self):
        url = self.root + "audit/"
        self.assertEqual(self.client.get(url).status_code, 404)
        self.member.role = "admin"
        self.member.save()
        Audit.objects.bulk_create(
            [
                Audit(workspace=space, action="review", target="hidden")
                for space in [self.space] * 26 + [self.other]
            ]
        )
        first = self.client.get(url).json()
        self.assertEqual(first["count"], 26)
        self.assertEqual(len(first["results"]), 25)
        self.assertNotIn("hidden", str(first))
        self.assertEqual(len(self.client.get(url + "?page=2").json()["results"]), 1)
        self.assertEqual(self.client.get(url + "?page=0").status_code, 400)
        self.assertEqual(
            self.client.get(f"/api/v1/workspaces/{self.other.pk}/audit/").status_code,
            404,
        )
