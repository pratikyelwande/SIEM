from django.test import TestCase

from scripts.synthetic_inventory import sample

from . import test_reports, tests
from .models import ServiceReport


class Topology(TestCase):
    def test_map(self):
        test_reports.Inventory.setUp(self)
        for row in (self.first, self.change):
            self.assertEqual(tests.NetworkTests.send(self, row).status_code, 202)
        for flag in [False, True]:
            self.assertEqual(
                test_reports.Inventory.upload(self, sample(flag)).status_code, 201
            )
        path = self.url + "topology/"
        data = self.browser.get(path).json()
        kinds = [e["kind"] for e in data["edges"]]
        self.assertIn("default gateway", kinds)
        self.assertIn("reply at hop 1", kinds)
        self.assertNotIn("reply at hop 2", kinds)
        self.assertTrue(any("flow" in k for k in kinds))
        self.assertTrue(all(e["at"] and e["event"] for e in data["edges"]))
        self.assertEqual(data["assets"][0]["counts"]["newly open"], 1)
        self.assertEqual(
            self.browser.get(self.url + "runs/?kind=capture").json()["count"], 2
        )
        self.assertEqual(
            self.browser.get(self.url + "runs/?kind=command").status_code, 400
        )
        self.member.role = "analyst"
        self.member.save()
        for url in (
            path,
            self.url + "runs/?kind=route",
            self.url + "runs/?kind=capture",
        ):
            raw = self.browser.get(url).content.decode()
            for secret in (
                "192.0.2.",
                "10.20.",
                "2001:db8",
                "02:00:",
                "40501",
                ServiceReport.objects.first().digest,
            ):
                self.assertNotIn(secret, raw)
        self.member.delete()
        self.assertEqual(self.browser.get(path).status_code, 404)
