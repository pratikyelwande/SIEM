from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from django.test import TestCase
from django.utils import timezone

from python_agent.lab_helper import Simulator, execute

from . import tests
from .models import NetworkInterface, Occurrence


class Planning(TestCase):
    def setUp(self):
        tests.NetworkTests.setUp(self)
        self.assertEqual(tests.NetworkTests.send(self, self.first).status_code, 202)
        self.i = NetworkInterface.objects.get()
        self.base = f"/api/v1/network/workspaces/{self.agent.workspace_id}/"
        self.url = self.base + "schedules/"
        self.pk = str(uuid4())
        self.local = f"/api/v1/network/schedules/{self.pk}/local/"
        self.due = timezone.now() + timedelta(minutes=1)

    def local_post(self, action, **data):
        return self.sender.post(self.local, dict(action=action, **data), format="json")

    def propose(self, kind="inventory"):
        data = dict(
            id=self.pk,
            kind=kind,
            interface=str(self.i.pk),
            start=self.due.isoformat(),
            count=3,
            interval=120,
        )
        self.assertEqual(
            self.browser.post(self.url, data, format="json").status_code, 201
        )
        self.assertEqual(
            self.browser.post(self.url, data, format="json").status_code, 200
        )
        plan = self.local_post("preview").json()
        self.auth = dict(plan=plan, approval=str(uuid4()))
        self.assertEqual(self.local_post("claim", **self.auth).status_code, 403)
        self.assertEqual(
            self.local_post("approve", **self.auth, operator="uid:1000").status_code,
            200,
        )
        self.assertEqual(Occurrence.objects.count(), 3)
        self.assertEqual(
            self.browser.post(self.local, {}, format="json").status_code, 401
        )

    def test_once_missed_cancel(self):
        self.propose()
        with patch("network.planning.timezone.now", return_value=self.due):
            claim = self.local_post("claim", **self.auth).json()
            self.assertEqual(
                self.local_post("claim", **self.auth).json(), {"wait": True}
            )
            result = dict(
                approval=self.auth["approval"],
                run=claim["run"],
                result=dict(event=claim["fixture_event"]),
            )
            for _ in range(2):
                self.assertEqual(self.local_post("finish", **result).status_code, 200)
        with patch(
            "network.planning.timezone.now",
            return_value=self.due + timedelta(seconds=160),
        ):
            self.assertEqual(
                self.local_post("claim", **self.auth).json(), {"wait": True}
            )
            self.assertEqual(
                self.browser.post(
                    self.url + self.pk + "/cancel/", {}, format="json"
                ).status_code,
                200,
            )
        self.assertEqual(
            list(Occurrence.objects.values_list("status", flat=True)),
            ["complete", "missed", "cancelled"],
        )
        self.assertEqual(self.local_post("claim", **self.auth).json(), {"done": True})

    def test_simulation_and_role_loss(self):
        self.propose("simulation")
        with patch("network.planning.timezone.now", return_value=self.due):
            r = self.local_post("claim", **self.auth).json()
            result = execute(Simulator())
            self.assertEqual(
                self.local_post(
                    "finish",
                    approval=self.auth["approval"],
                    run=r["run"],
                    result=result,
                ).status_code,
                200,
            )
        self.assertEqual(Occurrence.objects.first().rollback, "verified")
        self.member.role = "analyst"
        self.member.save()
        self.assertEqual(self.local_post("claim", **self.auth).status_code, 403)
        self.assertEqual(
            self.browser.post(self.url, {}, format="json").status_code, 403
        )
        self.assertNotIn("02:00:", str(self.browser.get(self.url).json()))

    def test_window_matches_only_observed_interval(self):
        now = timezone.now()
        body = dict(
            interface=str(self.i.pk),
            kind="mac",
            reason="maintenance",
            start=now.isoformat(),
            end=self.due.isoformat(),
        )
        self.assertEqual(
            self.browser.post(self.base + "windows/", body, format="json").status_code,
            201,
        )
        for when, mac, count in [
            (now + timedelta(seconds=10), "02:00:00:00:00:22", 1),
            (self.due, "02:00:00:00:00:33", 0),
        ]:
            data = dict(
                self.first,
                observed=when.isoformat(),
                capture=None,
                route=None,
                observation_id=str(uuid4()),
                identity=dict(
                    self.first["identity"],
                    mac=mac,
                    ipv4=dict(status="disabled", address=None, checked=None),
                    ipv6=dict(status="disabled", address=None, checked=None),
                ),
            )
            self.assertEqual(tests.NetworkTests.send(self, data).status_code, 202)
            self.i.refresh_from_db()
            self.assertTrue(tests.score())
            self.assertEqual(tests.Incident.objects.count(), 1 - count)
            change = self.i.current.change
            self.assertEqual(change.windows.count(), count)
            self.assertIsNone(change.actor)
            if not count:
                self.assertEqual(change.status, "unexplained")

    def test_abandoned_start_stays_unverified_after_restart(self):
        self.propose("simulation")
        with patch("network.planning.timezone.now", return_value=self.due):
            self.assertIn("run", self.local_post("claim", **self.auth).json())
        with patch(
            "network.planning.timezone.now",
            return_value=self.due + timedelta(seconds=100),
        ):
            self.assertEqual(
                self.local_post("claim", **self.auth).json(), {"wait": True}
            )
            data = self.browser.get(self.url).json()["results"][0]
        self.assertEqual(data["runs"][0]["rollback"], "unverified")
        self.assertEqual(Occurrence.objects.first().status, "unverified")

    def test_namespace_and_unbounded_schedule_denied(self):
        data = dict(
            id=self.pk,
            kind="namespace",
            interface=str(self.i.pk),
            start=self.due.isoformat(),
            count=1,
            interval=120,
        )
        for key in (
            data,
            dict(data, kind="inventory", count=100),
            dict(data, kind="simulation", command="unsafe"),
        ):
            self.assertEqual(
                self.browser.post(self.url, key, format="json").status_code, 400
            )
        self.assertFalse(Occurrence.objects.exists())

    def test_identity_citations_and_missing_snapshot(self):
        from incidents.models import Alert

        self.assertEqual(tests.NetworkTests.send(self, self.change).status_code, 202)
        self.assertTrue(tests.score())
        alert = Alert.objects.get()
        url = self.base + "analysis/identity/" + str(alert.pk) + "/"
        with patch("network.analyst.internal", return_value={}) as model:
            answer = self.browser.post(
                url, dict(question="explain"), format="json"
            ).json()
            self.assertEqual(answer["status"], "evidence_only")
            self.assertEqual(len(answer["citations"]), 2)
            self.assertNotIn("10.20.", str(answer) + str(model.call_args))
            tests.ScoreJob.objects.update(event_ids=[str(uuid4()), str(uuid4())])
            missing = self.browser.post(
                url, dict(question="explain"), format="json"
            ).json()
            self.assertEqual(missing["status"], "abstained")
            self.assertFalse(missing["citations"])
            model.assert_called_once()

    def test_requested_value_and_vpn_masking(self):
        now = timezone.now()
        body = dict(
            interface=str(self.i.pk),
            kind="mac",
            reason="planned work",
            start=now.isoformat(),
            end=self.due.isoformat(),
            requested="02:00:00:00:00:11",
        )
        path = self.base + "windows/"
        self.assertEqual(
            self.browser.post(
                path, dict(body, requested="not-an-address"), format="json"
            ).status_code,
            400,
        )
        self.assertEqual(self.browser.post(path, body, format="json").status_code, 201)
        for n, mac in enumerate(["02:00:00:00:00:22", body["requested"]]):
            disabled = dict(status="disabled", address=None, checked=None)
            data = dict(
                self.first,
                observed=(now + timedelta(seconds=n + 1)).isoformat(),
                capture=None,
                route=None,
                observation_id=str(uuid4()),
                identity=dict(
                    self.first["identity"],
                    mac=mac,
                    ipv4=disabled,
                    ipv6=disabled,
                    vpn=dict(state="connected", addresses=["10.5.0.22/32"]),
                ),
            )
            self.assertEqual(tests.NetworkTests.send(self, data).status_code, 202)
            self.i.refresh_from_db()
            self.assertEqual(self.i.current.change.windows.count(), n)
            with patch(
                "network.planning.timezone.now", return_value=now + timedelta(seconds=5)
            ):
                (window,) = self.browser.get(
                    path + "?interface=" + str(self.i.pk)
                ).json()["results"]
            readings = window["readings"]
            self.assertEqual(readings["previous"], self.first["identity"]["mac"])
            self.assertEqual(readings["latest"], mac)
            self.assertEqual(bool(readings["matched_at"]), bool(n))
        self.assertEqual(
            self.browser.get(path + "?interface=" + str(uuid4())).json()["count"], 0
        )
        self.member.role = "analyst"
        self.member.save()
        self.assertIsNone(self.browser.get(path).json()["results"][0]["requested"])
        self.assertIsNone(self.browser.get(path).json()["results"][0]["readings"])
        raw = self.browser.get("/api/v1/network/interfaces/").json()
        self.assertNotIn("10.5.0.22", str(raw))

    def test_window_distinguishes_missing_observation_and_same_value(self):
        path = self.base + "windows/"
        body = dict(
            interface=str(self.i.pk),
            kind="mac",
            reason="Review",
            start=self.due.isoformat(),
            end=(self.due + timedelta(hours=1)).isoformat(),
            requested=self.first["identity"]["mac"],
        )
        self.assertEqual(self.browser.post(path, body, format="json").status_code, 400)
        body["requested"] = "02-00-00-FF-00-AD"
        result = self.browser.post(path, body, format="json")
        self.assertEqual(result.status_code, 201)
        self.assertEqual(result.json()["requested"], "02:00:00:ff:00:ad")
        self.assertEqual(self.browser.post(path, body, format="json").status_code, 409)
        (window,) = self.browser.get(path).json()["results"]
        self.assertIsNone(window["readings"]["latest_at"])
        self.assertIsNone(window["readings"]["matched_at"])
        self.member.delete()
        self.assertEqual(self.browser.get(path).status_code, 404)
