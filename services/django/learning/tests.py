import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from accounts.models import Audit, Membership, User, Workspace
from agents.models import Agent
from detection.models import ScoreJob, Stream
from detection.scoring import Unavailable
from django.test import TestCase
from django.utils import timezone
from incidents.models import Activity, Alert, Incident
from rest_framework.test import APIClient
from telemetry.models import Delivery

from ml.triage import FEATURES, decision, digest

from .data import collect
from .models import Demo, Policy, TrainingRun
from .worker import exclusive, work


def trained(job, data, fd, poor=False):
    m = dict(macro_f1=0.2 if poor else 0.9, recall=0.9, fpr=0.02, p95_ms=1)
    vals = dict(holdout=m, fresh=m)
    previous = vals if job.policy.champion_id else None
    fake = dict(
        snapshot=digest(data),
        features=FEATURES,
        threshold=0.5,
        workspace=job.policy.workspace_id,
        family="logistic",
        source="synthetic",
    )
    return dict(
        artifact=fake,
        card=dict(threshold=0.5, probe=0.75, peak_mb=60),
        candidate=vals,
        champion=previous,
        reasons=decision(vals, previous, 60),
    )


def service(operation, body):
    assert operation == "triage"
    return dict(version=body["version"], features=FEATURES, threshold=0.5, score=0.75)


class LearningTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        env = patch.dict(os.environ, SIEM_TRAINING_ROOT=tmp.name)
        env.start()
        self.addCleanup(env.stop)
        self.ws = Workspace.objects.create(name="Learning")
        self.user = User.objects.create_user("admin@example.org")
        self.role = Membership.objects.create(
            user=self.user, workspace=self.ws, role="admin"
        )
        self.api = APIClient()
        self.api.force_authenticate(self.user)
        self.url = f"/api/v1/workspaces/{self.ws.pk}/learning/logistic/"

    def call(self, action, **kwargs):
        return self.api.post(
            self.url + "actions/", dict(action=action, **kwargs), format="json"
        )

    def state(self):
        return self.api.get(self.url).json()

    def enable(self):
        self.assertEqual(
            self.call("configure", enabled=True, hours=0, acknowledge=True).status_code,
            204,
        )

    def demo(self):
        self.enable()
        Demo.objects.create(workspace=self.ws)
        self.assertEqual(self.call("queue").status_code, 202)
        with patch("learning.worker.execute", side_effect=trained):
            job = work()
        self.assertEqual(job.status, "completed")
        return job.model.pk

    def test_empty_unreviewed_scope_cancel_and_dedup(self):
        self.assertFalse(self.state()["enabled"])
        self.assertEqual(self.call("queue").status_code, 409)
        self.assertEqual(
            self.call(
                "configure", enabled=True, hours=1, acknowledge=False
            ).status_code,
            400,
        )
        self.assertEqual(self.call("queue", path="/").status_code, 400)
        self.enable()
        run = self.call("queue").json()
        self.assertEqual(self.call("queue").status_code, 409)
        self.call("cancel", run=run["id"])
        self.assertEqual(self.state()["results"][0]["status"], "cancelled")
        self.call("queue")
        with patch("learning.worker.execute") as execute:
            job = work()
            self.assertEqual(job.status, "skipped")
            execute.assert_not_called()
        self.assertEqual(self.state()["results"][0]["drift"]["eligible"], 0)
        self.role.delete()
        self.assertEqual(self.api.get(self.url).status_code, 404)
        self.assertEqual(self.call("queue").status_code, 404)

    @patch("learning.views.internal", side_effect=service)
    def test_approval_and_rollback(self, internal):
        first = self.demo()
        self.assertIsNone(self.state()["active"])
        payload = dict(version=first, acknowledge=True, generation=0)
        self.role.role = "analyst"
        self.role.save()
        self.assertEqual(self.call("approve", **payload).status_code, 403)
        self.assertEqual(
            self.call("configure", enabled=True, hours=0, acknowledge=True).status_code,
            403,
        )
        self.role.role = "admin"
        self.role.save()
        self.assertEqual(self.call("approve", **payload).status_code, 200)
        self.assertEqual(self.call("approve", **payload).status_code, 409)
        self.call("queue")
        self.assertEqual(work().status, "skipped")
        Demo.objects.update(size=120)
        self.call("queue")
        with patch("learning.worker.execute", side_effect=trained):
            second = work().model
        self.assertEqual(second.evaluation.compared, first)
        self.assertEqual(
            self.call(
                "approve", version=second.pk, generation=1, acknowledge=True
            ).status_code,
            200,
        )
        self.assertEqual(
            self.api.post(self.url + "score/", {}, format="json").json()["version"],
            second.pk,
        )
        self.assertEqual(
            self.api.post(
                self.url + "score/", {"incident": str(uuid4())}, format="json"
            ).status_code,
            409,
        )
        self.assertEqual(
            self.call(
                "rollback", version=second.pk, generation=2, acknowledge=True
            ).status_code,
            200,
        )
        self.assertEqual(
            self.api.post(self.url + "score/", {}, format="json").json()["version"],
            first,
        )
        self.assertEqual(self.state()["deployment_count"], 3)
        self.assertEqual(
            self.call(
                "rollback", version=first, generation=3, acknowledge=True
            ).status_code,
            200,
        )
        self.assertIsNone(self.state()["active"])

    def test_failure_and_retry_leave_champion_intact(self):
        first = self.demo()
        with patch("learning.views.internal", side_effect=service):
            self.assertEqual(
                self.call(
                    "approve", version=first, generation=0, acknowledge=True
                ).status_code,
                200,
            )
        Demo.objects.update(size=120)
        self.call("queue")
        with patch("learning.worker.execute", side_effect=TimeoutError):
            failed = work()
        self.assertEqual(failed.status, "failed")
        self.assertEqual(self.call("retry", run=str(failed.pk)).status_code, 202)
        with patch(
            "learning.worker.execute",
            side_effect=lambda *args: trained(*args, poor=True),
        ):
            bad = work().model
        self.assertEqual(bad.verdict, "rejected")
        self.assertEqual(
            self.call(
                "approve", version=bad.pk, generation=1, acknowledge=True
            ).status_code,
            409,
        )
        self.assertEqual(self.state()["active"], first)
        with patch("learning.views.internal", side_effect=Unavailable):
            self.assertEqual(
                self.api.post(self.url + "score/", {}, format="json").status_code, 503
            )
        self.assertIsNone(self.state()["checks"][0]["score"])

    def test_schedule_restart_exclusivity_and_damaged_artifact(self):
        self.call("configure", enabled=True, hours=1, acknowledge=True)
        Policy.objects.update(due=timezone.now())
        Demo.objects.create(workspace=self.ws)
        with exclusive(), self.assertRaises(BlockingIOError):
            work()
        with (
            patch("learning.worker.execute", side_effect=KeyboardInterrupt),
            self.assertRaises(KeyboardInterrupt),
        ):
            work()
        old = TrainingRun.objects.get()
        self.assertEqual(old.status, "running")
        with patch("learning.worker.execute", side_effect=trained):
            recovered = work()
        self.assertEqual(old.snapshot_id, recovered.snapshot_id)
        self.assertEqual(recovered.attempts, 2)
        self.assertIsNone(work())
        self.assertTrue(Audit.objects.filter(action="training.recovered").exists())
        version = recovered.model.pk
        (self.root / version).write_text("{}")
        self.assertEqual(
            self.call(
                "approve", version=version, generation=0, acknowledge=True
            ).status_code,
            409,
        )
        self.assertIsNone(self.state()["active"])

    def test_real_feedback_uses_only_scoped_reviewed_evidence(self):
        agent = Agent.objects.create(name="Local", workspace=self.ws)
        stream = Stream.objects.create(
            agent=agent, source="linux.auth", detector="auth_failures"
        )
        now = timezone.now()
        incident = Incident.objects.create(
            stream=stream, status="resolved", bucket=now, severity="high"
        )
        events = [
            Delivery.objects.create(
                agent=agent,
                event_id=uuid4(),
                document=dict(
                    source="linux.auth",
                    event_type="auth.failure",
                    parser_version="linux-file-2",
                    message="private data",
                ),
                state="indexed",
            )
            for _ in range(3)
        ]
        job = ScoreJob.objects.create(
            stream=stream,
            last=events[-1],
            event_ids=[str(e.event_id) for e in events],
            observed=now,
            feature_version="auth-v1",
            state="complete",
            score=3,
            threshold=3,
            scored_at=now,
        )
        Alert.objects.create(incident=incident, detection=job)
        self.assertEqual(collect(self.ws.pk, "autoencoder")[2], dict(unreviewed=1))

        def mark(decision):
            Activity.objects.create(
                incident=incident,
                actor=self.user,
                action="feedback",
                decision=decision,
                note="private data",
            )

        mark("false_positive")
        row = collect(self.ws.pk, "autoencoder")[1][0]
        self.assertFalse(row["normal"])
        for secret in (
            "private data",
            str(agent.pk),
            self.user.email,
            str(incident.pk),
        ):
            self.assertNotIn(secret, json.dumps(row))
        self.url = self.url.replace("logistic", "autoencoder")
        self.assertEqual(
            self.call(
                "curate", incident=str(incident.pk), enabled=True, acknowledge=True
            ).status_code,
            204,
        )
        self.assertTrue(collect(self.ws.pk, "autoencoder")[1][0]["normal"])
        self.assertFalse(collect(self.ws.pk, "logistic")[1][0]["normal"])
        mark("confirmed")
        self.assertEqual(collect(self.ws.pk, "autoencoder")[2], dict(conflict=1))

    def test_disable_cancels_queue_and_denies_untrusted_submissions(self):
        self.enable()
        self.call("queue")
        self.assertEqual(
            self.call(
                "configure", enabled=False, hours=0, acknowledge=True
            ).status_code,
            204,
        )
        self.assertEqual(self.state()["results"][0]["status"], "cancelled")
        self.assertIsNone(work())
        self.assertEqual(
            self.api.post(self.url + "score/", {}, format="json").status_code, 409
        )
        self.assertEqual(
            self.call(
                "configure", enabled=True, hours="5", acknowledge=True
            ).status_code,
            400,
        )

    def test_cancellation_at_registration_and_drift_report(self):
        self.enable()
        self.call("queue")
        from ml.triage import fixture

        rows = fixture(100)
        for r in rows[-20:]:
            r["sample"]["x"][2] = 1700

        def cancel_after_fit(job, data, fd):
            TrainingRun.objects.filter(pk=job.pk).update(cancelled=True)
            return trained(job, data, fd)

        with (
            patch("learning.worker.collect", return_value=("synthetic", rows, {})),
            patch("learning.worker.execute", side_effect=cancel_after_fit),
        ):
            item = work()
        self.assertEqual(item.status, "cancelled")
        self.assertEqual(item.drift.report["status"], "shift")
        self.assertIsNone(self.state()["latest"])
