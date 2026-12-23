import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from python_agent.collector import collect, get, open_state, pending
from python_agent.health import connectivity, send, transfer, wireless


class HealthTests(unittest.TestCase):
    def test_logs_metadata(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "app.log"
            path.write_text("ERROR raw message with a secret\n")
            db = open_state(Path(folder))
            self.addCleanup(db.close)
            collect(db, path, False, "linux.app")
            collect(db, path, False, "linux.app")
            self.assertEqual(len(pending(db)), 1)
            self.assertEqual(pending(db)[0]["severity"], "error")
            self.assertNotIn("raw message", str(pending(db)))
            path.write_text("header\nheader\n wifi0: 0000  35.  -62. -256\n")
            self.assertEqual(wireless("wifi0", path), -62)
            self.assertIsNone(wireless("lo", path))

    @patch("python_agent.health.output")
    def test_connectivity_opt_in(self, run):
        self.assertEqual(connectivity("lo", False), ("disabled", None))
        run.assert_not_called()
        run.return_value = "204"
        self.assertEqual(connectivity("lo", True)[0], "reached")
        run.return_value = "302"
        self.assertEqual(connectivity("lo", True), ("failed", None))

    @patch("python_agent.health.validate")
    def test_durable_sample(self, validate):
        with tempfile.TemporaryDirectory() as folder:
            db = open_state(Path(folder))
            self.addCleanup(db.close)
            client = Mock()
            client.post.side_effect = [
                ConnectionError(),
                {"id": "example", "interval": 1},
                {"id": "example", "interval": 300},
            ]
            generate = Mock(return_value={"id": "example"})
            with self.assertRaises(ConnectionError):
                send(db, client, generate)
            with self.assertRaises(ValueError):
                send(db, client, generate)
            self.assertEqual(send(db, client, generate), 300)
            generate.assert_called_once()
            self.assertFalse(get(db, "health.pending"))

    def test_application_security_signal_is_metadata_only(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "app.log"
            path.write_text(
                "WARNING SQL injection detector flagged an event with password private\n"
            )
            db = open_state(Path(folder))
            self.addCleanup(db.close)
            collect(db, path, False, "linux.app")
            item = pending(db)[0]
            self.assertEqual(item["event_type"], "app.sql_signal")
            self.assertNotIn("private", str(item))

    @patch("python_agent.health.validate")
    def test_offline_before_heartbeat_keeps_one_sample_and_log_queue(self, validate):
        with tempfile.TemporaryDirectory() as folder:
            db = open_state(Path(folder))
            self.addCleanup(db.close)
            path = Path(folder) / "app.log"
            path.write_text("ERROR sensitive content\n")
            collect(db, path, False, "linux.app")
            measure = Mock(return_value={"id": "sample"})
            ack = {"id": "sample", "interval": 300}
            client = Mock()
            client.post.side_effect = [ConnectionError(), ack, ConnectionError()]
            for _ in range(2):
                with self.assertRaises(ConnectionError):
                    transfer(db, client, measure)
            measure.assert_called_once()
            self.assertEqual(len(pending(db)), 1)
            self.assertEqual(
                client.post.call_args_list[0], client.post.call_args_list[1]
            )
            self.assertNotIn("sensitive", str(client.post.call_args_list))
            with patch("python_agent.health.sync", return_value=1):
                client.post.side_effect = [ack]
                self.assertEqual(transfer(db, client, measure), (300, 1))
            self.assertEqual(
                client.post.call_args.args[1]["delivery"],
                dict(queued=1, previous="failed"),
            )
