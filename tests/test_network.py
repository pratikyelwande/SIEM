import json
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from python_agent.collector import get, open_state
from python_agent.network import (
    approved_export,
    egress,
    flush,
    inventory,
    ipv4_mode,
    output,
    prepare,
)
from python_agent.network_schema import validate


class NetworkAgentTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.db = open_state(self.path)
        self.addCleanup(self.db.close)
        self.fixture = Path(__file__).parent / "fixtures" / "network-change.json"
        self.args = SimpleNamespace(fixture=self.fixture, lab_export=None)

    @patch("python_agent.network.output")
    def test_linux_inventory_no_inferred_permanent_address(self, run):
        run.side_effect = [
            json.dumps(
                [
                    dict(
                        ifname="lab0",
                        operstate="UP",
                        address="02:00:00:00:00:01",
                        addr_info=[dict(family="inet", local="10.0.0.1", prefixlen=24)],
                    )
                ]
            ),
            '[{"gateway":"10.0.0.254"}]',
            "[]",
            FileNotFoundError(),
        ]
        data = inventory("lab0")
        self.assertEqual(data["state"], "up")
        self.assertEqual(data["gateways"], ["10.0.0.254"])
        self.assertIsNone(data["permanent_mac"])
        with self.assertRaises(ValueError):
            inventory("-bad")
        self.assertEqual(run.call_count, 4)
        self.assertEqual(data["ipv4_mode"], "unknown")

    @patch("python_agent.network.output")
    def test_only_known_active_profile_methods(self, run):
        from python_agent.network import profile_modes

        for method, expected in (
            ("auto", "unknown"),
            ("manual", "static"),
            ("dhcp", "dhcp"),
        ):
            run.side_effect = [
                "46de11df-8c4a-4fdc-9ada-018716186235",
                "auto\n" + method,
            ]
            self.assertEqual(profile_modes("lab0"), ("dhcp", expected))
        for method, expected in (
            ("auto", "dhcp"),
            ("manual", "static"),
            ("shared", "unknown"),
            ("disabled", "disabled"),
        ):
            run.side_effect = ["46de11df-8c4a-4fdc-9ada-018716186235", method]
            self.assertEqual(ipv4_mode("lab0"), expected)
        run.side_effect = ["not-a-uuid"]
        self.assertEqual(ipv4_mode("lab0"), "unknown")

    def test_excess_output_is_rejected(self):
        with self.assertRaises(ValueError):
            output(["/usr/bin/printf", "too long"], 2)

    @patch("python_agent.network.output")
    def test_public_opt_in_caches_errors_and_success_separately(self, run):
        self.assertEqual(egress(self.db, "lab0", "ipv4", False)["status"], "disabled")
        run.assert_not_called()
        run.side_effect = ["8.8.8.8", TimeoutError()]
        for _ in range(2):
            self.assertEqual(
                egress(self.db, "lab0", "ipv4", True)["address"], "8.8.8.8"
            )
            self.assertEqual(egress(self.db, "lab0", "ipv6", True)["status"], "error")
        self.assertEqual(run.call_count, 2)
        self.assertIn("if!lab0", run.call_args.args[0])

    def test_pending_is_durable_until_receipt_matches(self):
        prepare(self.db, self.args)
        body = get(self.db, "network.pending")
        client = Mock()
        client.post.side_effect = [
            ConnectionError(),
            {"observation_id": "wrong"},
            {"observation_id": json.loads(body)["observation_id"], "duplicate": True},
        ]
        with self.assertRaises(ConnectionError):
            flush(self.db, client)
        with self.assertRaises(ValueError):
            flush(self.db, client)
        self.assertEqual(get(self.db, "network.pending"), body)
        self.assertTrue(flush(self.db, client))
        self.assertFalse(flush(self.db, client))

    @patch(
        "python_agent.network.now",
        return_value=datetime(2025, 1, 1, 10, 1, 31, tzinfo=UTC),
    )
    @patch("python_agent.network.inventory")
    def test_lab_approval_rate_limit_and_payload_rejection(self, local, clock):
        policy = self.path / "network-policy.json"
        export = self.path / "measurement.json"
        data = json.loads(self.fixture.read_text())
        local.return_value = data["identity"]
        settings = dict(
            interface="lab0", allow_flows=True, route_destination="10.20.2.9"
        )
        policy.write_text(json.dumps(settings))
        export.write_text(
            json.dumps(
                dict(interface="lab0", capture=data["capture"], route=data["route"])
            )
        )
        policy.chmod(0o600)
        export.chmod(0o644)
        with self.assertRaises(ValueError):
            approved_export(self.path, "lab0", export)
        export.chmod(0o600)
        for change in [
            dict(interface="lab1"),
            dict(allow_flows=False),
            dict(route_destination="10.20.2.10"),
        ]:
            policy.write_text(json.dumps({**settings, **change}))
            with self.assertRaises(ValueError):
                approved_export(self.path, "lab0", export)
        policy.write_text(json.dumps(settings))
        args = SimpleNamespace(
            fixture=None,
            state=self.path,
            interface="lab0",
            public_egress=False,
            lab_export=export,
        )
        prepare(self.db, args)
        payload = json.loads(get(self.db, "network.pending"))
        payload["capture"]["flows"][0]["payload"] = "forbidden"
        with self.assertRaises(ValueError):
            validate(payload)
        with self.db:
            self.db.execute("DELETE FROM settings WHERE key='network.pending'")
        with self.assertRaises(ValueError):
            prepare(self.db, args)
        self.assertFalse(get(self.db, "network.pending"))

    def test_on_demand_route_private_adapter_and_cooldown(self):
        import socket
        from concurrent.futures import ThreadPoolExecutor

        from python_agent.network import request_route

        policy = self.path / "network-policy.json"

        def approve(destination):
            policy.write_text(
                json.dumps(
                    dict(
                        interface="lab0",
                        route_destination=destination,
                        allow_flows=False,
                    )
                )
            )
            policy.chmod(0o600)

        approve("192.0.2.1")
        with self.assertRaises(ValueError):
            request_route(self.db, self.path, "lab0")
        approve("10.20.2.9")
        with (
            socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as test,
            ThreadPoolExecutor(1) as pool,
        ):
            path = self.path / "lab-route.sock"
            test.bind(str(path))
            path.chmod(0o600)
            test.settimeout(3)
            test.listen()

            def respond():
                with test.accept()[0] as connection:
                    request = json.loads(connection.recv(1024))
                    reply = json.loads(self.fixture.read_text())["route"]
                    reply["at"] = datetime.now(UTC).isoformat()
                    connection.sendall(json.dumps(reply).encode())
                    return request

            future = pool.submit(respond)
            result = request_route(self.db, self.path, "lab0")
            self.assertEqual(
                future.result(),
                dict(
                    interface="lab0",
                    destination="10.20.2.9",
                    max_hops=8,
                    timeout_ms=1000,
                ),
            )
            self.assertIsNone(result["hops"][1]["address"])
        with self.assertRaises(ValueError):
            request_route(self.db, self.path, "lab0")

    def test_missing_adapter_reports_unavailable(self):
        from python_agent.network import request_route

        policy = self.path / "network-policy.json"
        policy.write_text(
            json.dumps(
                dict(interface="lab0", route_destination="10.20.2.9", allow_flows=False)
            )
        )
        policy.chmod(0o600)
        result = request_route(self.db, self.path, "lab0")
        self.assertEqual(result["status"], "unavailable")
        self.assertEqual(result["hops"], [])

    @patch("python_agent.network.output")
    def test_approved_openvpn_only_and_no_lan_addresses(self, run):
        from uuid import uuid4

        from python_agent.network import openvpn_status

        profile = uuid4()
        run.side_effect = [
            "org.freedesktop.NetworkManager.openvpn",
            "activated",
            "10.1.0.3/24\n10.9.0.2/32",
            "",
        ]
        self.assertEqual(
            openvpn_status(profile, ["10.1.0.3/24"]),
            {"state": "connected", "addresses": ["10.9.0.2/32"]},
        )
        for call in run.call_args_list:
            args = call.args[0]
            self.assertEqual(args[-4:], ["connection", "show", "uuid", str(profile)])
            self.assertNotIn("--show-secrets", args)
        run.side_effect = ["org.freedesktop.NetworkManager.openvpn", ""]
        self.assertEqual(openvpn_status(profile, [])["state"], "disconnected")
        run.side_effect = ["unrecognized"]
        self.assertEqual(openvpn_status(profile, [])["state"], "unknown")
