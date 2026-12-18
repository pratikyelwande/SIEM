from unittest.mock import patch
from uuid import uuid4

from accounts.models import Membership, User, Workspace
from agents.models import Agent
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .management.commands.index_events import MAX_ATTEMPTS, deliver
from .models import Delivery
from .search import Unavailable


class IngestionTests(TestCase):
    def setUp(self):
        self.scope = Workspace.objects.create(name="Lab")
        self.agent = Agent(name="Endpoint", workspace=self.scope)
        self.token = self.agent.issue()
        self.agent.save()
        self.other = Agent.objects.create(
            name="Other", workspace=Workspace.objects.create(name="Elsewhere")
        )
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + self.token)
        self.event = {
            "event_id": str(uuid4()),
            "source": "fixture",
            "parser_version": "p1",
            "schema_version": "1",
            "observed_at_utc": "2025-01-01T00:00:00Z",
            "message": "sample",
            "event_type": "auth",
            "severity": "info",
            "attributes": {},
        }
        self.user = User.objects.create_user("member@example.org")
        Membership.objects.create(user=self.user, workspace=self.scope, role="analyst")

    def send(self, *events, agent=None):
        return self.client.post(
            "/api/v1/events/batch/",
            {"events": events, "agent_id": str((agent or self.agent).pk)},
            format="json",
        )

    def test_heartbeat_scope_rotation_and_revoke(self):
        def beat(agent):
            return self.client.post(
                f"/api/v1/agents/{agent.pk}/heartbeat/", {}, format="json"
            )

        self.assertEqual(beat(self.other).status_code, 403)
        self.assertEqual(beat(self.agent).status_code, 200)
        self.agent.refresh_from_db()
        self.other.refresh_from_db()
        self.assertIsNotNone(self.agent.last_seen)
        self.assertIsNone(self.other.last_seen)
        token = self.agent.issue()
        self.agent.save()
        self.assertEqual(beat(self.agent).status_code, 401)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + token)
        self.assertEqual(beat(self.agent).status_code, 200)
        self.agent.key_digest = None
        self.agent.save()
        self.assertEqual(self.send(self.event).status_code, 401)

    def test_bad_batches_fail_atomically(self):
        self.assertEqual(self.send(self.event, agent=self.other).status_code, 403)
        self.assertEqual(self.send().status_code, 400)
        self.assertEqual(self.send(*([self.event] * 101)).status_code, 400)
        for bad in [
            {"message": ""},
            {"workspace_id": 5},
            {"observed_at_utc": "invalid"},
            {"attributes": {"a": {}}},
            {"severity": "unknown"},
            {"schema_version": "2"},
        ]:
            self.assertEqual(
                self.send(self.event, {**self.event, **bad}).status_code, 400
            )
        self.assertEqual(
            self.client.post(
                "/api/v1/events/batch/",
                data="x" * 262145,
                content_type="application/json",
            ).status_code,
            413,
        )
        self.client.credentials()
        self.client.force_login(self.user)
        self.assertEqual(self.send(self.event).status_code, 401)
        self.assertFalse(Delivery.objects.exists())

    def test_dedup_redaction_and_conflict(self):
        event = dict(self.event, message="token=do-not-store")
        response = self.send(event, event)
        self.assertEqual(response.status_code, 202, response.content)
        self.assertEqual(response.json(), {"accepted": 1, "duplicates": 1})
        self.assertEqual(self.send(event).json()["duplicates"], 1)
        self.assertEqual(
            self.send(dict(event, event_id=str(uuid4())), self.event).status_code, 409
        )
        self.assertEqual(Delivery.objects.get().document["message"], "[redacted]")

    @patch("telemetry.management.commands.index_events.index_document")
    def test_worker_retry_dead_letter_and_recovery(self, write):
        self.send(self.event)
        write.side_effect = Unavailable("search unavailable")
        for _ in range(MAX_ATTEMPTS):
            Delivery.objects.update(due=timezone.now())
            self.assertFalse(deliver())
            self.assertIsNone(deliver())
        self.assertEqual(Delivery.objects.get().state, "failed")
        write.side_effect = None
        from django.core.management import call_command

        call_command("index_events", retry_failed=True)
        self.assertEqual(Delivery.objects.get().state, "indexed")
        self.assertIsNone(deliver())
        call_command("index_events", replay_indexed=True)
        self.assertEqual(write.call_count, MAX_ATTEMPTS + 2)
        self.assertEqual(write.call_args_list[0], write.call_args_list[-1])

    @patch("telemetry.search.call")
    def test_search_scope_and_unavailability(self, call):
        path = "/api/v1/events/"
        self.assertEqual(self.client.get(path).status_code, 401)
        self.client.credentials()
        self.client.force_login(self.user)
        self.assertEqual(
            self.client.get(path, {"agent_id": self.other.id}).status_code, 404
        )
        self.assertEqual(self.client.get(path, {"page": 401}).status_code, 400)
        call.assert_not_called()
        call.return_value = {"hits": {"hits": [], "total": {"value": 0}}}
        self.assertEqual(
            self.client.get(path, {"q": "sample", "severity": "info"}).status_code, 200
        )
        query = call.call_args.args[2]["query"]["bool"]
        self.assertIn({"terms": {"workspace_id": [self.scope.pk]}}, query["filter"])
        self.assertIn({"term": {"severity": "info"}}, query["filter"])
        call.return_value = {
            "hits": {
                "hits": [{"_source": {"workspace_id": self.other.workspace_id}}],
                "total": {"value": 1},
            }
        }
        self.assertEqual(self.client.get(path).status_code, 503)
        call.side_effect = Unavailable("secret")
        self.assertEqual(self.client.get(path).status_code, 503)
