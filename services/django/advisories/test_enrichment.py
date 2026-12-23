from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from detection.models import RuleEvidence
from detection.operations import service
from django.core.management import CommandError, call_command
from django.test import TestCase
from django.utils import timezone
from incidents.models import Activity
from network import tests
from network.models import LabAsset, ServiceReport
from network.reports import detect

from .enrichment import projection, refresh
from .feeds import publish
from .models import Citation, Feed, PackageStatus, VendorReview


class Enrichment(TestCase):
    def setUp(self):
        tests.NetworkTests.setUp(self)
        self.now = timezone.now()
        self.ws = self.agent.workspace_id
        asset = LabAsset.objects.create(
            target="192.0.2.55",
            workspace_id=self.ws,
            agent=self.agent,
            approved_by=self.admin,
            fixture=True,
        )
        for i, state in enumerate(("closed", "open")):
            report = ServiceReport.objects.create(
                asset=asset,
                imported_by=self.admin,
                reported=self.now - timedelta(minutes=1 - i),
                ports=[
                    dict(
                        service="http",
                        protocol="tcp",
                        port=80,
                        state=state,
                        product="synthetic",
                        version="1.0",
                    )
                ],
            )
            detect(report)
        self.assertTrue(service())
        self.assertFalse(service())
        self.entry = RuleEvidence.objects.get()
        self.incident = self.entry.job.alert.incident
        self.url = f"/api/v1/incidents/{self.incident.pk}/"
        self.cve = "CVE-2099-99234"
        publish(
            "nvd",
            dict(
                vulnerabilities=[
                    dict(
                        cve=dict(
                            id=self.cve,
                            lastModified=self.now.replace(tzinfo=None).isoformat(),
                            descriptions=[
                                dict(lang="en", value="Untrusted fixture text")
                            ],
                        )
                    )
                ]
            ),
        )
        review = VendorReview.objects.create(
            agent=self.agent, observed=self.now, digest="f" * 64, package_count=1
        )
        self.status = PackageStatus.objects.create(
            review=review,
            advisory_id=self.cve,
            package="synthetic",
            installed="1.0",
            status="affected",
            reference="FIXTURE",
        )

    def check_projection(self):
        refresh(self.entry.pk)
        self.entry.refresh_from_db()
        return projection(self.entry)

    def test_vendor_decision_and_outage(self):
        self.assertEqual(self.check_projection()[1][0]["status"], "applicable")
        self.status.status = "not_affected"
        self.status.save()
        self.assertEqual(self.check_projection()[1][0]["status"], "not_applicable")
        self.status.status = "fixed"
        self.status.save()
        self.assertEqual(self.check_projection()[1][0]["status"], "fixed")
        Citation.objects.update(checked=self.now - timedelta(days=4))
        self.assertEqual(self.check_projection()[0], "stale_or_offline")
        Citation.objects.update(checked=self.now)
        self.status.installed = "1.1"
        self.status.save()
        self.assertEqual(self.check_projection()[0], "vendor_review_required")
        self.status.installed = "1.0"
        self.status.save()
        Feed.objects.update(succeeded=self.now - timedelta(days=4))
        self.assertEqual(self.check_projection()[0], "stale_or_offline")
        report = self.entry.finding.after
        del report.ports[0]["version"]
        report.save()
        self.assertEqual(self.check_projection(), ("insufficient_evidence", []))

    @patch("advisories.management.commands.refresh_citation.build_opener")
    def test_outage_retains_receipts_and_minimal_query(self, opener):
        Feed.objects.update(checked=self.now - timedelta(hours=1))
        opener.return_value.open.side_effect = OSError()
        for _ in range(2):
            with self.assertRaises(CommandError):
                call_command(
                    "refresh_citation",
                    source="nvd",
                    workspace_id=self.ws,
                    cve=self.cve,
                    allow_public_refresh=True,
                )
        opener.return_value.open.assert_called_once_with(
            "https://services.nvd.nist.gov/rest/json/cves/2.0?cveIds=" + self.cve,
            timeout=8,
        )
        self.assertEqual(self.check_projection()[0], "stale_or_offline")

    def test_scoped_citations_and_audit(self):
        self.check_projection()
        data = self.browser.get(self.url + "evidence/").json()
        self.assertEqual(data["mode"], "evidence_only")
        self.assertEqual(data["advisories"][0]["cve"], self.cve)
        self.assertNotIn("Untrusted fixture text", str(data))
        self.assertNotIn("192.0.", str(data))
        for action in ("raise", "note", "lower", "dismiss"):
            body = dict(request_id=str(uuid4()), action=action, note="Verified fixture")
            for _ in range(2):
                self.assertEqual(
                    self.browser.post(
                        self.url + "actions/", body, format="json"
                    ).status_code,
                    200,
                )
            self.assertEqual(Activity.objects.filter(action=action).count(), 1)
        self.member.delete()
        self.assertEqual(self.browser.get(self.url + "evidence/").status_code, 404)
