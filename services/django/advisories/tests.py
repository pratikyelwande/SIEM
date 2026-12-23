"""Only synthetic advisory, package and incident data."""

import json
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from accounts.models import Membership, User, Workspace
from agents.models import Agent
from detection.models import ScoreJob, Stream
from django.core.management import CommandError, call_command
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from incidents.models import Activity, Alert, Incident
from rest_framework.test import APIClient
from telemetry.models import Delivery

from .feeds import publish
from .models import Advisory, Citation, Feed, VendorReview
from .reviews import record
from .training import prepare

ID = "CVE-2099-12345"
STAMP = "2025-01-02T12:00:00Z"
LATER = "2025-01-03T12:00:00Z"


def kev():
    return dict(
        dateReleased=STAMP,
        count=1,
        vulnerabilities=[
            dict(
                cveID=ID,
                vulnerabilityName="Synthetic fixture",
                shortDescription="Exercise only",
                requiredAction="Follow vendor guidance.",
            )
        ],
    )


def cve(key=ID):
    return dict(
        cveMetadata=dict(cveId=key, dateUpdated=STAMP, state="PUBLISHED"),
        containers=dict(
            cna=dict(
                descriptions=[dict(lang="en", value="Synthetic record")],
                metrics=[dict(cvssV3_1=dict(baseScore=7.4))],
            )
        ),
    )


class Setup:
    def setUp(self):
        self.ws = Workspace.objects.create(name="Test")
        self.other = Workspace.objects.create(name="Other")
        self.agent = Agent.objects.create(workspace=self.ws, name="Test device")
        self.user = User.objects.create_user("person@example.org")
        self.member = Membership.objects.create(
            user=self.user, workspace=self.ws, role="admin"
        )
        self.browser = APIClient()
        self.browser.force_authenticate(self.user)
        self.path = f"/api/v1/workspaces/{self.ws.pk}/"
        self.url = self.path + "advisories/"
        self.packages = self.url + ID + "/packages/"
        self.report = dict(
            agent_id=str(self.agent.pk),
            observed=STAMP,
            inventory={"example": "1.0"},
            assessments=[
                dict(
                    package="example",
                    installed="1.0",
                    status="affected",
                    fixed="1.1",
                    cve=ID,
                    reference="TEST-01",
                )
            ],
        )


class CatalogTests(Setup, TestCase):
    def test_no_data_is_distinct_from_no_match(self):
        self.assertEqual(
            self.browser.get(self.url).json(),
            dict(count=0, results=[], feeds=[], reviewed_agents=0),
        )
        publish("kev", kev())
        result = self.browser.get(self.url + "?kev=true&severity=unknown").json()
        self.assertEqual(result["count"], 1)
        self.assertIsNone(result["results"][0]["score"])
        self.assertEqual(
            self.browser.get(self.url + "?status=affected").json()["count"], 0
        )
        self.assertEqual(self.browser.get(self.url + "?page=0").status_code, 400)
        self.assertEqual(self.browser.get(self.url + "?severity=bad").status_code, 400)
        self.assertEqual(APIClient().get(self.url).status_code, 401)

    def test_merge_search_filter_and_rollback(self):
        publish("kev", kev())
        publish("kev", kev())
        publish("cve", cve())
        publish(
            "osv",
            dict(id="TEST-123", aliases=[ID], modified=STAMP, summary="Example only"),
        )
        data = self.browser.get(self.url + "?severity=high&q=TEST-123").json()
        self.assertEqual(data["count"], 1)
        self.assertEqual(len(data["results"][0]["sources"]), 3)
        self.assertTrue(data["results"][0]["kev"])
        self.assertEqual(data["results"][0]["score"], 7.4)
        with self.assertRaises(KeyError):
            publish("cve", [cve("CVE-2099-7777"), {}])
        self.assertEqual(Advisory.objects.count(), 1)
        with self.assertRaises(ValueError):
            publish("kev", {**kev(), "dateReleased": "2025-01-01T12:00:00Z"})
        self.assertEqual(Citation.objects.count(), 3)
        new = kev()
        new["dateReleased"] = LATER
        new["vulnerabilities"][0]["cveID"] = "CVE-2099-12346"
        publish("kev", new)
        self.assertFalse(
            self.browser.get(self.url + "?q=" + ID).json()["results"][0]["kev"]
        )
        self.assertEqual(self.browser.get(self.url).json()["count"], 2)

    @patch("advisories.management.commands.sync_advisories.fetch_kev")
    def test_failed_sync_retains_catalog_and_reports_recovery(self, fetch):
        publish("kev", kev())
        fetch.return_value = dict(kev(), count=2)
        with self.assertRaises(CommandError):
            call_command("sync_advisories", source="kev")
        self.assertTrue(Feed.objects.get().error)
        self.assertEqual(Citation.objects.count(), 1)
        fetch.return_value = kev()
        call_command("sync_advisories", source="kev")
        self.assertFalse(Feed.objects.get().error)

    def test_vendor_snapshot_is_scoped_and_version_exact(self):
        publish("cve", cve())
        with self.assertRaises(Agent.DoesNotExist):
            record(self.other.pk, self.report)
        with self.assertRaises(ValueError):
            record(self.ws.pk, dict(self.report, inventory={"example": "2.0"}))
        self.assertFalse(VendorReview.objects.exists())
        for _ in range(2):
            record(self.ws.pk, self.report)
        self.assertEqual(VendorReview.objects.count(), 1)
        self.assertEqual(
            self.browser.get(self.url + "?status=affected").json()["count"], 1
        )
        self.assertEqual(
            self.browser.get(self.packages).json()["results"][0]["installed"], "1.0"
        )
        self.member.role = "analyst"
        self.member.save()
        masked = self.browser.get(self.packages).json()["results"][0]
        for key in ("agent", "agent_id", "installed"):
            self.assertIsNone(masked[key])
        record(self.ws.pk, dict(self.report, observed=LATER, assessments=[]))
        self.assertEqual(self.browser.get(self.packages).json()["count"], 0)
        self.assertEqual(VendorReview.objects.count(), 2)
        self.member.delete()
        for path in (self.url, self.packages, self.path + "training-readiness/"):
            self.assertEqual(self.browser.get(path).status_code, 404)

    def test_rejected_record_and_invalid_scores(self):
        data = cve()
        data["containers"]["cna"]["metrics"][0]["cvssV3_1"]["baseScore"] = 20
        with self.assertRaises(ValueError):
            publish("cve", data)
        data["cveMetadata"]["state"] = "REJECTED"
        publish("cve", data)
        self.assertTrue(Advisory.objects.get().withdrawn)
        with self.assertRaises(ValueError):
            record(self.ws.pk, self.report)


class PreparationTests(Setup, TransactionTestCase):
    def incident(self, source="linux.auth"):
        stream, _ = Stream.objects.get_or_create(
            agent=self.agent, source=source, detector="auth_failures"
        )
        now = timezone.now()
        i = Incident.objects.create(
            stream=stream, status="resolved", bucket=now, severity="high"
        )
        delivery = Delivery.objects.create(
            agent=self.agent,
            event_id=uuid4(),
            document={"message": "private text"},
            state="indexed",
        )
        job = ScoreJob.objects.create(
            stream=stream,
            last=delivery,
            event_ids=[str(delivery.event_id)],
            observed=now,
            feature_version="test",
            state="complete",
            score=3,
            threshold=3,
            scored_at=now,
        )
        Alert.objects.create(incident=i, detection=job)
        return i

    def feedback(self, row, decision):
        return Activity.objects.create(
            incident=row,
            actor=self.user,
            action="feedback",
            decision=decision,
            note="private text",
        )

    def test_exclusions_and_split_metadata(self):
        self.feedback(self.incident("fixture"), "confirmed")
        self.incident()
        self.feedback(self.incident(), "uncertain")
        self.feedback(self.incident(), "expected")
        row = self.incident()
        self.feedback(row, "confirmed")
        self.feedback(row, "false_positive")
        stale = self.feedback(self.incident(), "confirmed")
        Activity.objects.filter(pk=stale.pk).update(
            at=timezone.now() - timedelta(hours=1)
        )
        self.feedback(self.incident(), "confirmed")
        self.feedback(self.incident(), "false_positive")
        data = prepare(self.ws.pk)
        self.assertEqual(
            data["manifest"]["counts"],
            dict(
                fixture=1,
                unreviewed=1,
                uncertain=1,
                expected=1,
                conflict=1,
                stale_review=1,
                confirmed=1,
                false_positive=1,
            ),
        )
        self.assertEqual(data["manifest"]["groups"], 1)
        self.assertEqual(
            data["manifest"], self.browser.get(self.path + "training-readiness/").json()
        )
        self.assertEqual(prepare(self.other.pk)["manifest"]["eligible"], 0)
        for private in (
            "private text",
            self.user.email,
            str(self.agent.pk),
            "score",
            "threshold",
        ):
            self.assertNotIn(private, json.dumps(data))

    def test_export_private_no_overwrite_no_empty_or_partial(self):
        with TemporaryDirectory() as directory:
            out = Path(directory) / "examples.json"

            def export():
                call_command("prepare_reviews", workspace_id=self.ws.pk, out=out)

            with self.assertRaises(CommandError):
                export()
            self.assertFalse(out.exists())
            self.feedback(self.incident(), "confirmed")
            self.feedback(self.incident(), "false_positive")
            with (
                patch("advisories.training.MAX_INCIDENTS", 1),
                self.assertRaises(CommandError),
            ):
                export()
            export()
            self.assertEqual(out.stat().st_mode & 0o777, 0o600)
            self.assertEqual(json.loads(out.read_text()), prepare(self.ws.pk))
            with self.assertRaises(CommandError):
                export()
