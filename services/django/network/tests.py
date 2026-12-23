import json
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from accounts.models import Audit, Membership, User, Workspace
from agents.models import Agent
from detection.models import ScoreJob
from detection.worker import deliver as score
from django.test import TestCase
from django.utils import timezone
from incidents.models import Incident
from knowledge.analysis import analyze
from rest_framework.test import APIClient
from telemetry.management.commands.index_events import deliver
from telemetry.models import Delivery
from telemetry.search import Unavailable

from .models import (
    BaselineSelection,
    CaptureSession,
    IdentitySnapshot,
    NetworkInterface,
)
from .search import document

BASE = "/api/v1/network/"


def fixture(label):
    return json.loads(
        (
            Path(__file__).resolve().parents[3] / f"tests/fixtures/network-{label}.json"
        ).read_text()
    )


def hits(capture):
    return {
        "timed_out": False,
        "_shards": {"failed": 0},
        "hits": {"hits": [{"_source": document(capture)}]},
    }


class NetworkTests(TestCase):
    def setUp(self):
        workspace = Workspace.objects.create(name="Local")
        self.agent = Agent(name="Lab", workspace=workspace)
        token = self.agent.issue()
        self.agent.save()
        self.sender = APIClient()
        self.sender.credentials(HTTP_AUTHORIZATION="Bearer " + token)
        self.admin = User.objects.create_user("operator@example.org")
        self.member = Membership.objects.create(
            workspace=workspace, user=self.admin, role="admin"
        )
        self.browser = APIClient()
        self.browser.force_authenticate(self.admin)
        self.first, self.change = (fixture(x) for x in ("first", "change"))

    def send(self, data, agent=None):
        return self.sender.post(
            BASE + "observations/",
            dict(data, agent_id=str(agent or self.agent.pk)),
            format="json",
        )

    def test_first_known_mac_and_unavailable_prior_lookup(self):
        self.first["identity"].update(
            mac=None, ipv6=dict(status="unknown", address=None, checked=None)
        )
        self.pair()
        data = self.browser.get(BASE + "interfaces/").json()["results"][0]
        self.assertIsNone(data["original"]["mac"])
        self.assertEqual(data["first_mac"], self.change["identity"]["mac"])
        self.member.role = "analyst"
        self.member.save()
        self.assertEqual(
            self.browser.get(BASE + "interfaces/").json()["results"][0]["first_mac"],
            "masked",
        )

    def test_profile_observation_backward_compatible(self):
        self.first["identity"]["ipv4_mode"] = "invalid"
        self.assertEqual(self.send(self.first).status_code, 400)
        self.first["identity"]["ipv4_mode"] = "dhcp"
        self.pair()
        row = self.browser.get(BASE + "interfaces/").json()["results"][0]
        self.assertEqual(row["original"]["ipv4_mode"], "dhcp")
        self.assertEqual(row["current"]["ipv4_mode"], "unknown")

    def test_scopes_and_identity(self):
        data = self.first["identity"]
        data.update(scopes=["external"])
        self.assertEqual(self.send(self.first).status_code, 400)
        data.update(scopes=["global"] * len(data["addresses"]), ipv6_mode="static")
        self.pair()
        self.assertEqual(NetworkInterface.objects.count(), 1)
        url = BASE + "interfaces/?workspace_id="
        self.assertEqual(self.browser.get(url + "9999").json()["count"], 0)
        item = self.browser.get(url + str(self.agent.workspace_id)).json()["results"][0]
        self.assertEqual(item["original"]["ipv6_mode"], "static")
        self.assertEqual(item["original"]["addresses"][0]["scope"], "global")
        self.assertEqual(item["current"]["addresses"][0]["scope"], "unknown")
        self.assertEqual(item["agent_id"], str(self.agent.pk))

    def pair(self):
        for data in (self.first, self.change):
            self.assertEqual(self.send(data).status_code, 202)
        self.interface = NetworkInterface.objects.get()
        self.path = BASE + f"interfaces/{self.interface.pk}/"
        self.capture = self.interface.current.capture
        self.flows = BASE + f"captures/{self.capture.pk}/flows/"

    def test_agent_receipts_conflicts_and_history(self):
        self.assertEqual(self.send(self.first, uuid4()).status_code, 403)
        self.assertEqual(
            APIClient()
            .post(BASE + "observations/", self.first, format="json")
            .status_code,
            401,
        )
        self.pair()
        self.assertEqual(self.send(self.first).json()["duplicate"], True)
        self.assertEqual(self.send(dict(self.first, name="other")).status_code, 409)
        self.assertEqual(
            self.send(dict(self.first, observation_id=str(uuid4()))).status_code, 409
        )
        self.assertEqual(IdentitySnapshot.objects.count(), 2)
        data = self.browser.get(self.path + "history/").json()["results"]
        self.assertNotEqual(data[0]["route"]["id"], data[1]["route"]["id"])
        self.assertEqual(
            data[0]["route"]["hops"][1], dict(ttl=2, address=None, rtt_ms=None)
        )
        self.assertEqual(
            data[0]["change"]["previous"]["mac"], self.first["identity"]["mac"]
        )
        self.assertEqual(data[0]["change"]["fields"], ["mac", "addresses", "ipv4"])
        self.assertEqual(data[0]["change"]["status"], "incomplete")
        self.assertEqual(
            self.browser.get(
                self.path + "history/?event_id=" + data[0]["event_id"]
            ).json()["count"],
            1,
        )
        self.assertEqual(self.browser.get(BASE + "interfaces/?page=0").status_code, 400)
        self.assertEqual(
            self.browser.get(BASE + "interfaces/?agent_id=" + str(uuid4())).json()[
                "count"
            ],
            0,
        )
        self.assertEqual(self.browser.get(self.flows).status_code, 503)
        self.agent.key_digest = None
        self.agent.save()
        self.assertEqual(self.send(self.change).status_code, 401)

    def test_schema_rejects_payload_hops_time_and_overflow(self):
        for mutate in [
            lambda d: d.update(workspace_id=1),
            lambda d: d["identity"].update(mac="invalid"),
            lambda d: d["identity"]["ipv6"].update(address="192.0.2.9"),
            lambda d: d["route"]["hops"][1].update(rtt_ms=1),
            lambda d: d["route"]["hops"][1].update(ttl=5),
            lambda d: d["capture"]["flows"][0].update(payload="forbidden"),
            lambda d: d["capture"]["flows"][0].update(src_port=65536),
            lambda d: d["capture"].update(status="complete"),
            lambda d: d["capture"].update(started="2025-01-01T10:00:00Z"),
            lambda d: d["capture"].update(flows=d["capture"]["flows"] * 13),
            lambda d: d.update(observed="2025-01-01"),
            lambda d: d.update(source="linux.network"),
        ]:
            bad = deepcopy(self.change)
            mutate(bad)
            self.assertEqual(self.send(bad).status_code, 400)
        self.assertFalse(Delivery.objects.exists())
        self.assertFalse(NetworkInterface.objects.exists())

    def test_baseline_audits_retry_and_stale_selection(self):
        self.pair()
        url = self.path + "baseline/"
        body = dict(snapshot_id=str(self.interface.current_id), request_id=str(uuid4()))
        self.assertEqual(
            self.browser.post(
                url,
                dict(body, snapshot_id=str(self.interface.original_id)),
                format="json",
            ).status_code,
            409,
        )
        for _ in range(2):
            self.assertEqual(
                self.browser.post(url, body, format="json").status_code, 200
            )
        self.assertEqual(BaselineSelection.objects.count(), 1)
        self.assertEqual(
            Audit.objects.filter(
                action="network.baseline.selected", actor=self.admin
            ).count(),
            1,
        )
        row = self.browser.get(BASE + "interfaces/").json()["results"][0]
        self.assertEqual(row["baseline"], row["current"])
        self.assertNotEqual(row["original"], row["current"])
        self.assertEqual(row["current"]["first"]["ipv4"]["address"], "192.0.2.10")
        self.assertEqual(row["current"]["last"]["ipv4"]["address"], "192.0.2.11")

    def test_error_does_not_erase_last_or_invent_change(self):
        self.assertEqual(self.send(self.first).status_code, 202)
        gap = deepcopy(self.first)
        gap.update(
            observation_id=str(uuid4()),
            observed="2025-01-01T10:01:00Z",
            capture=None,
            route=None,
        )
        gap["identity"]["ipv4"].update(status="error", address=None)
        self.assertEqual(self.send(gap).status_code, 202)
        self.assertFalse(ScoreJob.objects.exists())
        self.assertEqual(self.send(self.change).status_code, 202)
        row = NetworkInterface.objects.get().current
        self.assertIn("ipv4", row.change.fields)
        self.assertEqual(
            row.change.previous.last_egress["ipv4"]["address"], "192.0.2.10"
        )

    @patch("network.search.call")
    def test_scopes_mask_before_after_and_flows(self, search):
        self.pair()
        Delivery.objects.update(state="indexed")
        self.member.role = "analyst"
        self.member.save()
        search.return_value = hits(self.capture)
        for url in (BASE + "interfaces/", self.flows, self.path + "history/"):
            res = self.browser.get(url)
            self.assertContains(res, "masked")
            for private in ["10.20.", "192.0.2.", "2001:db8", "02:00:", "40501"]:
                self.assertNotContains(res, private)
        self.assertEqual(
            self.browser.post(self.path + "baseline/", {}, format="json").status_code,
            403,
        )
        self.assertTrue(Audit.objects.filter(action="network.baseline.denied").exists())
        self.member.delete()
        search.reset_mock()
        self.assertEqual(self.browser.get(BASE + "interfaces/").json()["count"], 0)
        self.assertEqual(self.browser.get(self.flows).status_code, 404)
        self.assertEqual(self.browser.get(self.path + "history/").status_code, 404)
        self.assertEqual(
            self.browser.post(self.path + "baseline/", {}, format="json").status_code,
            404,
        )
        search.assert_not_called()

    def test_vpn_transition_reports_before_after_egress_and_masks(self):
        before = deepcopy(self.first)
        before["identity"]["vpn"] = {"state": "disconnected", "addresses": []}
        self.assertEqual(self.send(before).status_code, 202)
        after = deepcopy(self.change)
        after.update(capture=None, route=None)
        after["identity"]["vpn"] = {
            "state": "connected",
            "addresses": ["10.8.0.6/24"],
        }
        after["identity"]["ipv4"]["address"] = "198.51.100.42"
        self.assertEqual(self.send(after).status_code, 202)
        item = self.browser.get(BASE + "interfaces/").json()["results"][0]
        transition = item["vpn_transition"]
        self.assertEqual(transition["before_state"], "disconnected")
        self.assertEqual(transition["after_state"], "connected")
        self.assertEqual(transition["after_addresses"], ["10.8.0.6/24"])
        self.assertEqual(transition["before_public"]["ipv4"]["address"], "192.0.2.10")
        self.assertEqual(transition["after_public"]["ipv4"]["address"], "198.51.100.42")
        self.member.role = "analyst"
        self.member.save()
        masked_item = self.browser.get(BASE + "interfaces/").json()["results"][0]
        t = masked_item["vpn_transition"]
        self.assertEqual(t["after_addresses"], ["masked"])
        self.assertEqual(t["before_public"]["ipv4"]["address"], "masked")
        self.assertEqual(t["after_public"]["ipv4"]["address"], "masked")

    @patch("network.search.call")
    def test_failed_partial_or_tampered_search_and_filters(self, search):
        self.pair()
        Delivery.objects.update(state="indexed")
        search.return_value = hits(self.capture)
        data = self.browser.get(self.flows + "?protocol=tcp").json()
        self.assertEqual((data["count"], len(data["trend"])), (3, 5))
        self.assertEqual(
            self.browser.get(self.flows + "?protocol=unknown").status_code, 400
        )
        self.assertEqual(self.browser.get(self.flows + "?page=2").json()["results"], [])
        self.assertEqual(len(search.call_args.args[2]["query"]["bool"]["filter"]), 3)
        bad = hits(self.capture)
        bad["hits"]["hits"][0]["_source"]["workspace_id"] += 1
        for response in (bad, {}, dict(hits(self.capture), timed_out=True)):
            search.return_value = response
            self.assertEqual(self.browser.get(self.flows).status_code, 503)

    @patch("telemetry.management.commands.index_events.index_document")
    @patch("network.search.call")
    def test_retry_index_and_correlate(self, search, index):
        self.pair()
        # Simulate an outstanding job from before the Phase 12 upgrade.
        ScoreJob.objects.update(version="network-rule-v1")
        self.assertEqual(score(), "waiting")
        search.side_effect = [
            Unavailable("offline"),
            {"result": "created"},
            {"result": "updated"},
        ]
        self.assertFalse(deliver())
        Delivery.objects.update(due=timezone.now())
        self.assertTrue(deliver())
        self.assertTrue(deliver())
        self.assertEqual(
            search.call_args_list[0].args[1], search.call_args_list[1].args[1]
        )
        ScoreJob.objects.update(due=timezone.now())
        self.assertTrue(score())
        job = ScoreJob.objects.get()
        self.assertEqual((job.version, job.score), ("network-rule-v1", 3))
        self.assertEqual(Incident.objects.get().stream.agent, self.agent)
        self.assertEqual(len(job.evidence()), 2)
        self.assertNotIn("10.20.", json.dumps(job.last.document))
        self.assertIn("unsupported_question", str(analyze(job, "What changed?", None)))
        self.assertEqual(CaptureSession.objects.count(), 2)

    def test_unexplained_change_and_agent_grouping(self):
        for index, mac in enumerate(
            ["02:00:00:00:00:01", "02:00:00:00:00:02", "02:00:00:00:00:03"]
        ):
            data = deepcopy(self.first)
            data.update(
                observation_id=str(uuid4()),
                observed=f"2025-01-01T10:0{index}:30Z",
                capture=None,
                route=None,
            )
            data["identity"].update(
                mac=mac, ipv6={"address": None, "status": "disabled", "checked": None}
            )
            self.assertEqual(self.send(data).status_code, 202)
        self.assertEqual(
            NetworkInterface.objects.get().current.change.status, "unexplained"
        )
        Delivery.objects.update(state="indexed")
        self.assertTrue(score())
        self.assertTrue(score())
        self.assertEqual(Incident.objects.count(), 1)
        self.assertEqual(ScoreJob.objects.count(), 2)

    def test_local_endpoint_required_and_flow_page_boundary(self):
        data = deepcopy(self.change)
        row = data["capture"]["flows"][0]
        row["src"] = "10.20.0.19"
        self.assertEqual(self.send(data).status_code, 400)
        row["src"] = "10.20.0.11"
        data["capture"]["flows"] = [row] * 64
        self.assertEqual(self.send(data).status_code, 202)
        Delivery.objects.update(state="indexed")
        capture = CaptureSession.objects.get()
        with patch("network.search.call", return_value=hits(capture)):
            response = self.browser.get(
                BASE + f"captures/{capture.pk}/flows/?page=3"
            ).json()
            self.assertEqual((response["count"], len(response["results"])), (64, 14))

    def test_receipt_throttle_and_session_audit(self):
        for _ in range(12):
            self.assertIn(self.send(self.change).status_code, (200, 202))
        self.assertEqual(self.send(self.change).status_code, 429)
        for action in ("network.capture.incomplete", "network.route.reached"):
            self.assertEqual(Audit.objects.filter(action=action).count(), 1)
