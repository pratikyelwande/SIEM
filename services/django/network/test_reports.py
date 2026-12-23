from django.core.cache import cache
from django.test import TestCase

from scripts.synthetic_inventory import sample

from . import tests
from .models import ServiceReport


class Inventory(TestCase):
    def setUp(self):
        cache.clear()
        tests.NetworkTests.setUp(self)
        self.ws = self.agent.workspace_id
        self.url = f"/api/v1/network/workspaces/{self.ws}/"
        self.path = self.url + "reports/"
        self.assets = self.url + "assets/"
        self.asset = self.browser.post(
            self.assets,
            dict(target="192.0.2.20", authorized=True, fixture=True),
            format="json",
        ).json()["id"]

    def upload(self, data):
        return self.browser.post(self.path, data, content_type="application/xml")

    def test_lookup_returns_latest_observation_only_for_current_approval(self):
        path = self.assets + "lookup/"
        address = {"target": "192.0.2.20"}

        def lookup():
            return self.browser.post(path, address, format="json")

        self.assertEqual(
            lookup().json(), dict(asset=self.asset, fixture=True, report=None)
        )
        latest = self.upload(sample(True)).json()["reports"][0]["id"]
        self.upload(sample())
        response = lookup()
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(
            response.json(), dict(asset=self.asset, fixture=True, report=latest)
        )
        self.browser.post(self.assets + self.asset + "/retire/", {}, format="json")
        self.assertEqual(lookup().status_code, 404)
        fresh = self.browser.post(
            self.assets, dict(**address, authorized=True), format="json"
        ).json()["id"]
        self.assertEqual(lookup().json(), dict(asset=fresh, fixture=False, report=None))
        self.assertEqual(ServiceReport.objects.count(), 2)

    def test_lookup_requires_admin_and_an_exact_workspace_address(self):
        from accounts.models import Membership, Workspace

        path = self.assets + "lookup/"
        target = dict(target="192.0.2.20")
        self.assertEqual(self.browser.get(path).status_code, 405)
        for invalid in (
            {"target": "192.0.2.0/24"},
            {"target": "example.invalid"},
            {"target": "::"},
            {**target, "authorized": True},
        ):
            self.assertEqual(
                self.browser.post(path, invalid, format="json").status_code, 400
            )
        other = Workspace.objects.create(name="Separate")
        Membership.objects.create(workspace=other, user=self.admin, role="admin")
        self.assertEqual(
            self.browser.post(
                path.replace(f"/{self.ws}/", f"/{other.pk}/"), target, format="json"
            ).status_code,
            404,
        )
        self.member.role = "analyst"
        self.member.save()
        for value in [target, {"target": "192.0.2.21"}]:
            self.assertEqual(
                self.browser.post(path, value, format="json").status_code, 403
            )
        self.member.delete()
        self.assertEqual(
            self.browser.post(path, target, format="json").status_code, 404
        )

    def test_lookup_normalizes_ipv6(self):
        asset = self.browser.post(
            self.assets, dict(target="2001:db8::5", authorized=True), format="json"
        ).json()["id"]
        result = self.browser.post(
            self.assets + "lookup/", dict(target="2001:0db8:0::5"), format="json"
        )
        self.assertEqual(result.json()["asset"], asset)

    def test_transitions(self):
        self.assertEqual(self.upload(sample()).status_code, 201)
        report = self.upload(sample(True)).json()["reports"][0]["id"]
        self.assertTrue(self.upload(sample(True)).json()["reports"][0]["duplicate"])
        self.assertEqual(ServiceReport.objects.count(), 2)
        path = self.path + report + "/"
        data = self.browser.get(path).json()
        self.assertEqual(
            [v["change"] for v in data["results"]],
            ["confirmed closure", "newly open", "service changed", "not observed"],
        )
        self.assertEqual(self.browser.get(path + "?state=open").json()["count"], 2)
        self.assertEqual(self.browser.get(path + "?before=" + report).status_code, 404)
        self.assertEqual(
            self.browser.get(self.assets + self.asset + "/reports/").json()["count"], 2
        )
        self.assertEqual(
            self.browser.get(
                path.replace(f"workspaces/{self.ws}", "workspaces/99999")
            ).status_code,
            404,
        )
        self.member.role = "analyst"
        self.member.save()
        d = self.browser.get(path).json()
        self.assertNotIn("192.0.", str(d))
        self.assertTrue(all(r["port"] is None for r in d["results"]))
        self.assertEqual(d["results"][2]["after"]["service"], "https")
        self.assertEqual(self.upload(sample()).status_code, 403)
        self.assertEqual(
            self.browser.post(self.assets, {}, format="json").status_code, 403
        )
        self.member.delete()
        self.assertEqual(self.browser.get(path).status_code, 404)

    def test_invalid_and_atomic(self):
        for body in [
            b"<broken",
            b"<!DOCTYPE nmaprun>" + sample(),
            b'<!DOCTYPE nmaprun [<!ENTITY x SYSTEM "file:///forbidden">]>' + sample(),
            sample().replace(b'22"', b'99999"'),
            sample().replace(b"<ports>", b"<script/><ports>"),
        ]:
            self.assertEqual(self.upload(body).status_code, 400)
        self.assertEqual(self.upload(b"x" * 262145).status_code, 413)
        bad = sample().replace(
            b"</nmaprun>",
            b'<host><address addrtype="ipv4" addr="192.0.2.88"/></host></nmaprun>',
        )
        self.assertEqual(self.upload(bad).status_code, 403)
        self.browser.post(self.assets + self.asset + "/retire/", {}, format="json")
        self.assertEqual(self.upload(sample()).status_code, 403)
        self.assertFalse(ServiceReport.objects.exists())

    def test_partial_and_conflict(self):
        self.upload(sample())
        self.assertEqual(
            self.upload(sample().replace(b'"closed"', b'"open"')).status_code, 409
        )
        key = self.upload(sample(True).replace(b'"closed"', b'"filtered"')).json()[
            "reports"
        ][0]["id"]
        self.assertEqual(
            self.browser.get(self.path + key + "/").json()["results"][0]["change"],
            "inconclusive",
        )

    def test_service_evidence_and_late_arrival(self):
        self.upload(sample(True))
        path = self.url + "findings/"
        self.assertEqual(self.browser.get(path).json()["count"], 0)
        self.upload(sample())
        self.upload(sample(True))
        page = self.browser.get(path).json()
        self.assertEqual(page["count"], 1)
        url = path + page["results"][0]["id"] + "/"
        row = self.browser.get(url).json()
        self.assertEqual((row["port"], row["service"]), (80, "http"))
        self.assertNotEqual(row["before"]["id"], row["after"]["id"])
        self.member.role = "analyst"
        self.member.save()
        limited = self.browser.get(url).json()
        self.assertEqual(
            (limited["target"], limited["port"], limited["service"]),
            ("masked", None, "http"),
        )
        self.assertEqual(
            self.browser.get(url.replace(f"/{self.ws}/", "/9999/")).status_code, 404
        )

    def test_cleanup_protects_report_pair(self):
        from datetime import timedelta

        from django.core.management import call_command
        from django.utils import timezone

        self.upload(sample().replace(b"1735725600", b"1735725500"))
        self.upload(sample())
        self.upload(sample(True))
        ServiceReport.objects.update(imported=timezone.now() - timedelta(days=7))
        call_command("prune_network", workspace_id=self.ws, days=2)
        self.assertEqual(ServiceReport.objects.count(), 3)
        call_command("prune_network", workspace_id=self.ws, days=2, apply=True)
        self.assertEqual(ServiceReport.objects.count(), 2)
        self.assertEqual(self.browser.get(self.url + "findings/").json()["count"], 1)

    def test_review_authorized_closed_vocabulary_and_abstention(self):
        from unittest.mock import patch

        self.upload(sample())
        self.upload(sample(True))
        row = self.browser.get(self.url + "findings/").json()["results"][0]
        url = self.url + "analysis/service/" + row["id"] + "/"
        self.member.role = "analyst"
        self.member.save()
        with patch("network.analyst.internal") as model:

            def ask(question):
                return self.browser.post(url, dict(question=question), format="json")

            self.assertEqual(ask("actor").json()["status"], "abstained")
            model.assert_not_called()
            model.return_value = dict(choice="configuration", citations=["E1", "E2"])
            data = ask("explain").json()
            self.assertEqual(data["status"], "grounded")
            self.assertEqual(
                [r["id"] for r in data["citations"]],
                [row["before"]["id"], row["after"]["id"]],
            )
            self.assertNotIn("192.0.", str(data) + str(model.call_args))
            model.return_value = dict(
                choice="visibility", citations=["E1", "E2"], secret="masked-value"
            )
            bad = ask("explain").json()
            self.assertIsNone(bad["inference"])
            self.assertNotIn("masked-value", str(bad))
            self.member.delete()
            self.assertEqual(ask("explain").status_code, 404)
            self.assertEqual(model.call_count, 2)

    def test_bound_assessment_and_untrusted_labels(self):
        xml = (
            sample()
            .replace(
                b'<service name="ssh"',
                b'<service product="Example" version="2.7" name="ssh"',
            )
            .replace(
                b"</host>",
                b'<os><osmatch name="Fixture Linux" accuracy="68"/></os></host>',
            )
        )
        path = self.path + "?asset="
        self.assertEqual(
            self.browser.post(
                path + "00000000-0000-4000-8000-000000000001",
                xml,
                content_type="application/xml",
            ).status_code,
            403,
        )
        r = self.browser.post(
            path + self.asset, xml, content_type="application/xml"
        ).json()["reports"][0]
        detail = self.path + r["id"] + "/"
        row = self.browser.get(detail).json()
        self.assertEqual((row["os_guess"], row["os_confidence"]), ("Fixture Linux", 68))
        self.assertEqual(row["results"][0]["after"]["version"], "2.7")
        self.assertEqual(row["report"]["states"], {"open": 3, "closed": 1})
        self.assertEqual(row["report"]["coverage"], "partial")
        self.assertEqual(self.upload(xml.replace(b'"68"', b'"101"')).status_code, 400)
        self.member.role = "analyst"
        self.member.save()
        text = self.browser.get(detail).content.decode()
        for value in ("Example", "Fixture Linux", "2.7"):
            self.assertNotIn(value, text)

    def test_cpe_parsing_validation_and_masking(self):
        xml = sample().replace(
            b'<service name="ssh"/>',
            b'<service name="ssh" product="OpenSSH" version="8.9"><cpe>cpe:/a:openbsd:openssh:8.9</cpe><cpe>cpe:2.3:a:openbsd:openssh:8.9:*:*:*:*:*:*:*</cpe></service>',
        )
        self.assertEqual(
            self.upload(
                xml.replace(
                    b"cpe:/a:openbsd:openssh:8.9",
                    b"cpe:/invalid bad value",
                )
            ).status_code,
            400,
        )
        r = self.upload(xml).json()["reports"][0]
        detail = self.path + r["id"] + "/"
        row = self.browser.get(detail).json()
        self.assertEqual(
            row["results"][0]["after"]["cpes"],
            [
                "cpe:/a:openbsd:openssh:8.9",
                "cpe:2.3:a:openbsd:openssh:8.9:*:*:*:*:*:*:*",
            ],
        )
        self.member.role = "analyst"
        self.member.save()
        masked = self.browser.get(detail).json()
        self.assertEqual(masked["results"][0]["after"]["cpes"], [])
        self.assertNotIn("openssh", str(masked).lower())
