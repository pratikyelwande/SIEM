"""All kernel operations are replaced by fakes, including preflight."""

import json
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch
from uuid import uuid4

from python_agent import lab
from python_agent import lab_helper as helper
from python_agent.collector import get, open_state
from python_agent.lab_schema import INTERFACE, ORIGINAL, PROFILE, PROPOSED, outcome


class LocalApproval(TestCase):
    def setUp(self):
        workspace = TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.dir = Path(workspace.name)
        self.db = open_state(self.dir)
        self.addCleanup(self.db.close)
        self.client = Mock()
        self.key = str(uuid4())
        self.policy = dict(
            request_id=self.key,
            interface=INTERFACE,
            profile=PROFILE,
            backend="simulator",
            cycles=1,
            interval_seconds=5,
        )
        self.plan = dict(
            **self.policy,
            agent_id=get(self.db, "id"),
            original=ORIGINAL,
            proposed=PROPOSED,
            expires=(datetime.now(UTC) + timedelta(minutes=14)).isoformat(),
            status="requested",
        )
        self.client.post.return_value = self.plan

    @patch("python_agent.lab.isolated_cycle")
    @patch("python_agent.lab.execute")
    @patch("builtins.print")
    def test_inspect_and_denied_approvals(self, _, execute, child):
        args = self.db, self.client, self.key, self.dir
        self.assertEqual(lab.run(*args, False), "requested")
        approval = self.dir / "lab-approval.json"
        approval.write_text(json.dumps(self.policy))
        approval.chmod(0o644)
        with self.assertRaises(ValueError):
            lab.run(*args, True)
        approval.chmod(0o600)
        with patch("builtins.input", return_value="yes"), self.assertRaises(ValueError):
            lab.run(*args, True)
        approval.write_text(json.dumps({**self.policy, "interface": "wlan0"}))
        with self.assertRaises(ValueError):
            lab.run(*args, True)
        self.assertTrue(
            all(
                args.args[1] == {"action": "inspect"}
                for args in self.client.post.call_args_list
            )
        )
        execute.assert_not_called()
        child.assert_not_called()

    @patch("builtins.print")
    @patch("python_agent.lab.sys.stdin.isatty", return_value=False)
    @patch("python_agent.lab.isolated_cycle")
    def test_namespace_rejects_redirected_approval(self, child, *_):
        self.client.post.return_value = dict(self.plan, backend="namespace")
        approval = self.dir / "lab-approval.json"
        approval.write_text(json.dumps(dict(self.policy, backend="namespace")))
        approval.chmod(0o600)
        with (
            patch("builtins.input", return_value="APPROVE namespace " + self.key),
            self.assertRaises(ValueError),
        ):
            lab.run(self.db, self.client, self.key, self.dir, True)
        self.client.post.assert_called_once()
        child.assert_not_called()

    @patch("python_agent.lab.isolated_cycle")
    @patch("builtins.print")
    def test_interactive_one_cycle_is_simulator_only(self, _, physical):
        def confirm():
            return lab.run(
                self.db, self.client, self.key, self.dir, True, simulate_once=True
            )

        with (
            patch("sys.stdin.isatty", return_value=False),
            self.assertRaises(ValueError),
        ):
            confirm()
        with (
            patch("sys.stdin.isatty", return_value=True),
            patch("builtins.input", return_value="APPROVE simulator " + self.key),
        ):
            for change in (
                dict(backend="namespace"),
                dict(cycles=2),
                dict(status="expired"),
            ):
                self.client.post.return_value = dict(self.plan, **change)
                with self.assertRaises(ValueError):
                    confirm()
            self.client.post.return_value = self.plan
            with (
                patch("builtins.input", return_value="wrong"),
                self.assertRaises(ValueError),
            ):
                confirm()
            self.client.post.side_effect = [
                self.plan,
                dict(self.plan, status="approved"),
                dict(self.plan, status="running"),
                dict(self.plan, status="restored"),
            ]
            self.assertEqual(confirm(), "restored")
        physical.assert_not_called()
        self.assertFalse(get(self.db, lab.PENDING))

    def test_no_target_override(self):
        for extra in (
            dict(interface="eth0"),
            dict(proposed=ORIGINAL),
            dict(cycles=4),
            dict(backend="system"),
            dict(agent_id=str(uuid4())),
            dict(command="anything"),
        ):
            with self.assertRaises(ValueError):
                lab.validate({**self.plan, **extra}, get(self.db, "id"), self.key)

    @patch("python_agent.lab.os.geteuid", return_value=1000)
    @patch("builtins.print")
    @patch("python_agent.lab.time.sleep")
    def test_cancel_between_cycles(self, sleep, *_):
        policy = dict(self.policy, cycles=2)
        plan = dict(self.plan, cycles=2)
        approval = self.dir / "lab-approval.json"
        approval.write_text(json.dumps(policy))
        approval.chmod(0o600)
        self.client.post.side_effect = [
            dict(plan, status=s)
            for s in ("requested", "approved", "running", "approved", "cancelled")
        ]
        with patch("builtins.input", return_value="APPROVE simulator " + self.key):
            self.assertEqual(
                lab.run(self.db, self.client, self.key, self.dir, True), "cancelled"
            )
        sleep.assert_called_once_with(5)
        self.assertIsNone(get(self.db, lab.PENDING))
        self.assertEqual(
            [c.args[1]["action"] for c in self.client.post.call_args_list],
            ["inspect", "approve", "start", "finish", "inspect"],
        )

    @patch("python_agent.lab.execute", wraps=helper.execute)
    def test_lost_ack_does_not_repeat_cycle(self, execute):
        self.client.post.side_effect = [
            dict(self.plan, status="running"),
            ConnectionError(),
            dict(self.plan, status="restored"),
        ]
        with self.assertRaises(ConnectionError):
            lab.cycle(self.db, self.client, self.key, self.plan, str(uuid4()), 1)
        with self.assertRaises(ValueError):
            lab.cycle(self.db, self.client, self.key, self.plan, str(uuid4()), 1)
        self.assertEqual(lab.flush(self.db, self.client)["status"], "restored")
        self.assertEqual(
            self.client.post.call_args_list[-1], self.client.post.call_args_list[-2]
        )
        self.assertIsNone(get(self.db, lab.PENDING))
        execute.assert_called_once()

    @patch("python_agent.lab.execute")
    def test_lost_start(self, execute):
        self.client.post.side_effect = [
            ConnectionError(),
            dict(self.plan, status="failed"),
        ]
        with self.assertRaises(ConnectionError):
            lab.cycle(self.db, self.client, self.key, self.plan, str(uuid4()), 1)
        lab.flush(self.db, self.client)
        self.assertEqual(self.client.post.call_args.args[1]["action"], "abandon")
        execute.assert_not_called()

    @patch("python_agent.lab.execute", side_effect=KeyboardInterrupt())
    def test_interrupted_before_proof(self, _):
        self.client.post.side_effect = [
            dict(self.plan, status="running"),
            dict(self.plan, status="restore_required"),
        ]
        with self.assertRaises(KeyboardInterrupt):
            lab.cycle(self.db, self.client, self.key, self.plan, str(uuid4()), 1)
        lab.flush(self.db, self.client)
        self.assertEqual(
            outcome(self.client.post.call_args.args[1]["result"]),
            ("restore_required", "unverified"),
        )


class IsolatedTest(TestCase):
    def test_restore_even_on_interrupt_or_verification_failure(self):
        for reading in (ORIGINAL, KeyboardInterrupt(), OSError()):
            adapter = Mock()
            adapter.read.side_effect = [ORIGINAL, reading, ORIGINAL]
            self.assertEqual(outcome(helper.execute(adapter)), ("failed", "verified"))
            adapter.set_profile.assert_called_with(ORIGINAL)
        adapter = Mock()
        adapter.read.side_effect = [ORIGINAL, PROPOSED, PROPOSED]
        self.assertEqual(
            outcome(helper.execute(adapter)), ("restore_required", "unverified")
        )
        adapter = Mock()
        adapter.read.return_value = PROPOSED
        self.assertEqual(outcome(helper.execute(adapter)), ("failed", "not_started"))
        adapter.set_profile.assert_not_called()

    @patch("python_agent.lab_helper.output")
    @patch("python_agent.lab_helper.os.getppid", return_value=42)
    @patch("python_agent.lab_helper.os.stat")
    @patch("python_agent.lab_helper.Path.read_text", return_value="0 1000 1")
    def test_reject_shared_namespace_and_default_route(self, mapping, stat, _, output):
        stat.return_value = SimpleNamespace(st_ino=3)
        with self.assertRaises(ValueError):
            helper.DisposableLink()
        output.assert_not_called()
        stat.side_effect = [SimpleNamespace(st_ino=3), SimpleNamespace(st_ino=4)]
        output.return_value = '[{"dst":"default","dev":"wlan0"}]'
        with self.assertRaises(ValueError):
            helper.DisposableLink()
        output.assert_called_once()
        self.assertIn("route", output.call_args.args[0])
        mapping.return_value = "0 0 1"
        with self.assertRaises(ValueError):
            helper.ensure_isolated()

    @patch("python_agent.lab_helper.ensure_isolated")
    @patch("python_agent.lab_helper.socket.if_nameindex")
    @patch("python_agent.lab_helper.socket.if_nametoindex", return_value=2)
    @patch("python_agent.lab_helper.output")
    def test_only_created_dummy(self, output, index, links, _):
        links.return_value = [(1, "lo"), (2, "wlan0")]
        with self.assertRaises(ValueError):
            helper.DisposableLink()
        output.assert_not_called()
        links.side_effect = lambda: (
            [(1, "lo"), (2, INTERFACE)] if output.called else [(1, "lo")]
        )
        current = {}

        def fake(argv):
            self.assertIn(INTERFACE, argv)
            if "-j" in argv:
                if "link" in argv:
                    return json.dumps([{"linkinfo": {"info_kind": "dummy"}}])
                addr = (
                    [
                        dict(
                            family="inet",
                            local=current["ip"].split("/")[0],
                            prefixlen=24,
                        )
                    ]
                    if "ip" in current
                    else []
                )
                return json.dumps(
                    [dict(address=current.get("mac"), flags=["UP"], addr_info=addr)]
                )
            if "del" in argv:
                self.assertEqual(current.pop("ip"), argv[4])
            if "address" in argv and "add" in argv:
                current["ip"] = argv[4]
            if argv[-2] == "address":
                current["mac"] = argv[-1]

        output.side_effect = fake
        adapter = helper.DisposableLink()
        self.assertEqual(outcome(helper.execute(adapter)), ("restored", "verified"))
        self.assertEqual(adapter.read(), ORIGINAL)
        index.return_value = 3
        with self.assertRaises(ValueError):
            adapter.read()

    @patch("python_agent.lab_helper.os.geteuid", return_value=1000)
    @patch("python_agent.lab_helper.subprocess.run")
    def test_namespace_launch_is_bounded_and_never_falls_back(self, run, uid):
        run.side_effect = subprocess.TimeoutExpired("fixture", 30)
        self.assertEqual(outcome(helper.isolated_cycle())[0], "restore_required")
        self.assertIn("--net", run.call_args.args[0])
        self.assertEqual(run.call_args.kwargs["env"], {"LC_ALL": "C"})
        uid.return_value = 0
        self.assertEqual(helper.isolated_cycle()["error"], "preflight")
        run.assert_called_once()
