import os
from datetime import UTC, datetime, timedelta
from unittest.mock import patch
from uuid import uuid4

from accounts.models import Audit, Membership, User, Workspace
from agents.models import Agent
from detection.models import ScoreJob
from detection.scoring import Result, Unavailable
from detection.worker import MAX_ATTEMPTS, claim, deliver, finish
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from telemetry.models import Delivery

from .models import Activity, Alert, Incident


def event(second, kind="auth.failure", source="fixture"):
    when = datetime(2025, 1, 1, tzinfo=UTC) + timedelta(seconds=second)
    return dict(
        event_id=str(uuid4()),
        observed_at_utc=when.isoformat(),
        source=source,
        parser_version="v1",
        schema_version="1",
        message="fixture",
        event_type=kind,
        severity="info",
        attributes={},
    )


@patch.dict(os.environ, SIEM_TRANSFORMER_VERSION="a" * 64)
class IncidentTests(TestCase):
    def setUp(self):
        self.workspace = Workspace.objects.create(name="Example")
        self.agent = Agent(name="Endpoint", workspace=self.workspace)
        self.sender = APIClient()
        self.sender.credentials(HTTP_AUTHORIZATION="Bearer " + self.agent.issue())
        self.agent.save()
        self.user = self.member("analyst")
        self.client = APIClient()
        self.client.force_login(self.user)

    def member(self, name, role="analyst", workspace=None):
        user = User.objects.create_user(name + "@example.org", name=name)
        Membership.objects.create(
            user=user, workspace=workspace or self.workspace, role=role
        )
        return user

    def send(self, events, code=202):
        response = self.sender.post(
            "/api/v1/events/batch/",
            {"agent_id": str(self.agent.pk), "events": events},
            format="json",
        )
        self.assertEqual(response.status_code, code)
        return response.json()

    def series(self, n=3):
        self.send([event(i) for i in range(n)])
        Delivery.objects.update(state="indexed")
        self.assertIs(deliver(), True)
        self.url = f"/api/v1/incidents/{Incident.objects.get().pk}/"

    def act(self, action, expected=200, **kwargs):
        data = {"action": action, "request_id": str(uuid4()), **kwargs}
        response = self.client.post(self.url + "actions/", data, format="json")
        self.assertEqual(response.status_code, expected)
        return response.json()

    def test_rollback_dedup_and_correlation(self):
        rows = [event(i) for i in range(6)]
        self.send(rows[:2])
        self.send([rows[2], dict(rows[0], message="changed")], 409)
        self.assertFalse(ScoreJob.objects.exists())
        self.send(rows[2:])
        self.assertEqual(self.send(rows)["duplicates"], 6)
        self.assertEqual(ScoreJob.objects.count(), 2)
        self.assertEqual(deliver(), "waiting")
        self.assertFalse(Alert.objects.exists())
        Delivery.objects.update(state="indexed")
        ScoreJob.objects.update(due=timezone.now())
        self.assertTrue(deliver())
        self.assertTrue(deliver())
        self.assertIsNone(deliver())
        self.assertEqual(Incident.objects.get().alerts.count(), 2)
        self.assertEqual(Activity.objects.count(), 2)
        data = self.client.get("/api/v1/alerts/").json()
        self.assertEqual(data["count"], 2)
        alert = data["results"][0]
        detail = self.client.get(f"/api/v1/alerts/{alert['id']}/").json()
        self.assertEqual(
            [e["event_id"] for e in detail["evidence"]], alert["job"]["event_ids"]
        )
        self.assertEqual(detail["job"]["threshold"], 3)
        self.assertEqual(detail["job"]["version"], "rule-v1")

    def test_success_timeout_regression_sources_and_bucket_boundary(self):
        self.send(
            [
                event(1),
                event(2),
                event(3, "auth.success"),
                event(4),
                event(5),
                event(350),
                event(351),
                event(100),
                event(101),
                event(102, source="linux.auth"),
            ]
        )
        self.assertFalse(ScoreJob.objects.exists())
        self.send([event(103), event(1800), event(1801), event(1802)])
        Delivery.objects.update(state="indexed")
        self.assertTrue(deliver())
        self.assertTrue(deliver())
        self.assertEqual(Incident.objects.count(), 2)
        self.send([event(103), event(104)])
        self.assertEqual(ScoreJob.objects.count(), 2)

    def test_stale_lease_cannot_duplicate(self):
        self.send([event(i) for i in range(3)])
        Delivery.objects.update(state="indexed")
        old = claim()
        self.assertIsNone(claim())
        ScoreJob.objects.update(due=timezone.now())
        self.assertTrue(deliver())
        self.assertFalse(finish(old, Result(8, 3, "fixture", "fixture")))
        self.assertEqual(Alert.objects.count(), 1)
        self.assertEqual(ScoreJob.objects.get().score, 3)

    def test_incomplete_evidence_never_generates_partial_scores(self):
        self.series(6)
        alert = Alert.objects.get()
        Delivery.objects.filter(
            event_id__in=[job.event_ids[0] for job in ScoreJob.objects.all()]
        ).delete()
        self.assertEqual(
            self.client.get(f"/api/v1/alerts/{alert.pk}/").status_code, 503
        )
        self.assertFalse(deliver())
        self.assertEqual(
            ScoreJob.objects.get(state="failed").error, "Incomplete scoring evidence"
        )
        self.assertEqual(Alert.objects.count(), 1)

    def test_index_failure_visible_and_recoverable(self):
        self.send([event(i) for i in range(3)])
        Delivery.objects.update(state="failed")
        self.assertFalse(deliver())
        self.assertEqual(ScoreJob.objects.get().error, "Evidence indexing failed")
        Delivery.objects.update(state="indexed")
        call_command("score_events", retry_failed=True)
        self.assertEqual(
            Audit.objects.get(action="scoring.cli_requeue").target,
            str(ScoreJob.objects.get().pk),
        )
        self.assertEqual(Alert.objects.count(), 1)

    @patch("detection.scoring.request_score")
    def test_model_unavailable_invalid_response_and_clean_retry(self, request_score):
        rows = [event(i, "bgl.KERNEL.RAS") for i in range(8)]
        self.send(rows[:5])
        self.send(rows[5:])
        Delivery.objects.update(state="indexed")
        valid = dict(
            schema_version="1",
            model_id="transformer",
            model_version="a" * 64,
            feature_version="flow5-bgl8-v1",
            event_ids=[e["event_id"] for e in rows],
            benchmark="bgl-2k",
            score_type="mean_next_event_nll",
            score=1.25,
            threshold=1.5,
            unknown_tokens=1,
            exceeds_threshold=False,
        )
        request_score.side_effect = [
            Unavailable("Inference HTTP 503"),
            dict(valid, event_ids=[]),
            dict(valid, model_version="b" * 64),
            dict(valid, score=float("nan")),
            dict(valid, exceeds_threshold=True),
            valid,
        ]
        for _ in range(MAX_ATTEMPTS):
            ScoreJob.objects.update(due=timezone.now())
            self.assertFalse(deliver())
            self.assertIsNone(ScoreJob.objects.get().score)
            self.assertFalse(Alert.objects.exists())
        status = self.client.get("/api/v1/scoring-jobs/?state=failed").json()
        self.assertEqual(status["counts"]["failed"], 1)
        self.assertEqual(status["results"][0]["error"], "Invalid model output")
        self.assertIsNone(deliver())
        with patch.dict(os.environ, SIEM_TRANSFORMER_VERSION="b" * 64):
            call_command("score_events", retry_failed=True)
        self.assertEqual(request_score.call_args.args[0]["model_version"], "a" * 64)
        self.assertFalse(Alert.objects.exists())
        self.assertEqual(ScoreJob.objects.get().score, 1.25)

    def test_no_model_pin(self):
        self.send([event(i, "bgl.KERNEL.RAS") for i in range(8)])
        Delivery.objects.update(state="indexed")
        with patch.dict(os.environ, SIEM_TRANSFORMER_VERSION=""):
            self.assertFalse(deliver())
        job = ScoreJob.objects.get()
        self.assertIn("not configured", job.error)
        self.assertEqual(job.state, "pending")
        self.assertFalse(Incident.objects.exists())

    def test_session_scope_and_csrf(self):
        self.series()
        detail = f"/api/v1/alerts/{Alert.objects.get().pk}/"
        strict = APIClient(enforce_csrf_checks=True)
        strict.force_login(self.user)
        self.assertEqual(
            strict.post(self.url + "actions/", {}, format="json").status_code, 403
        )
        self.assertEqual(self.sender.get(detail).status_code, 401)
        self.client.force_login(
            self.member("outsider", "admin", Workspace.objects.create(name="Other"))
        )
        for url in (self.url, detail):
            self.assertEqual(self.client.get(url).status_code, 404)
        self.act("claim", 404)
        for route in ("alerts/", "incidents/", "scoring-jobs/"):
            self.assertEqual(self.client.get("/api/v1/" + route).json()["count"], 0)
        self.assertEqual(Incident.objects.get().status, "open")

    def test_review_permissions_idempotency_redaction_and_reopen(self):
        self.series(6)
        self.act("resolve", 409)
        self.act("claim")
        key = str(uuid4())
        data = dict(request_id=key, decision="false_positive", note="token=abc")
        self.assertEqual(self.act("feedback", **data)["note"], "[redacted]")
        self.act("feedback", **data)
        self.act("feedback", 409, request_id=key, decision="confirmed")
        self.act("feedback", 400)
        self.act("claim", 400, owner=123)
        self.client.force_login(self.member("other"))
        self.act("release", 403)
        self.act("resolve", 403)
        self.act("feedback", decision="uncertain", note="Review")
        self.act("feedback", decision="expected", note="Planned maintenance")
        self.client.force_login(self.member("admin", "admin"))
        self.act("resolve")
        self.act("reopen")
        self.act("claim")
        self.act("release")
        self.act("claim")
        self.act("resolve")
        self.assertTrue(deliver())
        data = self.client.get(self.url).json()
        self.assertEqual(data["status"], "open")
        self.assertIsNone(data["owner"])
        self.assertEqual(data["timeline"]["results"][0]["action"], "reopened")
        self.assertEqual(Activity.objects.filter(action="feedback").count(), 3)
        self.assertEqual(
            Audit.objects.filter(actor=self.user, action="incident.feedback").count(), 1
        )
        self.assertTrue(Audit.objects.filter(action="incident.resolve.denied").exists())
        self.assertEqual(self.client.get(self.url + "?page=0").status_code, 400)
