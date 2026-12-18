import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from python_agent.collector import acknowledge, collect, get, open_state, pending
from python_agent.transport import Client, sync


class AgentTests(unittest.TestCase):
    def setUp(self):
        store = tempfile.TemporaryDirectory()
        self.addCleanup(store.cleanup)
        self.root = Path(store.name)
        self.db = open_state(self.root)
        self.addCleanup(self.db.close)
        self.log = self.root / "auth.log"

    def test_auth_outcomes_before_redaction(self):
        self.log.write_text(
            "Jan  2 03:04:05 host sshd[42]: Failed password for user\n"
            "2026-01-01T00:00:00Z host sshd-session[7]: Accepted publickey for user\n"
            "other[9]: untrusted sshd: Failed password for user\n"
        )
        collect(self.db, self.log, False)
        events = pending(self.db)
        self.assertEqual(
            [e["event_type"] for e in events],
            ["auth.failure", "auth.success", "auth.log"],
        )
        self.assertEqual(events[0]["message"], "[redacted]")
        self.assertEqual(events[0]["parser_version"], "linux-file-2")

    def test_restart_spool_and_cursor(self):
        self.log.write_text("hello\npassword=hidden\nincomplete")
        collect(self.db, self.log, False)
        events = pending(self.db)
        self.assertEqual(len(events), 2)
        self.assertEqual(events[1]["message"], "[redacted]")
        identity = get(self.db, "id")
        self.db.close()
        db = open_state(self.root)
        self.addCleanup(db.close)
        self.assertEqual(get(db, "id"), identity)
        self.assertEqual((self.root / "state.sqlite3").stat().st_mode & 0o777, 0o600)
        with self.log.open("a") as f:
            f.write(" line\n")
        collect(db, self.log, False)
        self.assertEqual(len(pending(db)), 3)
        self.assertEqual(pending(db)[:2], events)

    def test_bound_and_ack(self):
        self.log.write_text("one\ntwo\n")
        with patch("python_agent.collector.CAPACITY", 1):
            collect(self.db, self.log, False)
        events = pending(self.db)
        self.assertEqual(len(events), 1)
        with self.assertRaises(ValueError):
            acknowledge(self.db, events, {"accepted": 0, "duplicates": 0})
        acknowledge(self.db, events, {"accepted": 0, "duplicates": 1})
        collect(self.db, self.log, False)
        self.assertEqual(pending(self.db)[0]["message"], "two")

    def test_fixture_retry_and_malformed(self):
        sample = Path(__file__).parent / "fixtures/auth.jsonl"
        collect(self.db, sample, True)
        original = pending(self.db)
        client = Mock()
        heartbeat = {"agent_id": get(self.db, "id")}
        client.post.side_effect = [
            heartbeat,
            ConnectionError(),
            heartbeat,
            {"accepted": 0, "duplicates": 2},
        ]
        with self.assertRaises(ConnectionError):
            sync(self.db, client)
        self.assertEqual(original, pending(self.db))
        self.assertEqual(sync(self.db, client), 2)
        self.assertFalse(pending(self.db))
        self.log.write_text(sample.read_text() + "bad data\n")
        with self.assertRaises(ValueError):
            collect(self.db, self.log, True)
        self.assertFalse(pending(self.db))
        self.log.write_text(sample.read_text())
        collect(self.db, self.log, True)
        self.assertEqual(original, pending(self.db))

    def test_rotation_starts_a_new_stream(self):
        self.log.write_text("line\n")
        collect(self.db, self.log, False)
        self.log.rename(self.root / "auth.log.1")
        self.log.write_text("line\n")
        collect(self.db, self.log, False)
        self.assertEqual(len(pending(self.db)), 2)

    def test_tls_and_backoff(self):
        with self.assertRaises(ValueError):
            Client("http://example.org", "opaque")
        client = Client("http://127.0.0.1:8000", "opaque")
        with (
            patch("python_agent.transport.time.sleep") as sleep,
            self.assertRaises(ConnectionError),
        ):
            # Connection errors during request are retried.
            client.connection = Mock()
            client.connection.return_value.request.side_effect = OSError()
            client.post("events/batch/", {})
        self.assertEqual([c.args[0] for c in sleep.call_args_list], [1, 2])
