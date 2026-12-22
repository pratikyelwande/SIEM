import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock, patch
from uuid import uuid4

from python_agent.collector import get, open_state, put
from python_agent.schedule import run


class ScheduleTest(TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = open_state(Path(tmp.name))
        self.addCleanup(self.db.close)
        with self.db:
            put(self.db, "origin", "http://127.0.0.1")
        self.key = str(uuid4())
        self.plan = dict(
            id=self.key,
            agent=get(self.db, "id"),
            interface=str(uuid4()),
            name="lab0",
            source="fixture",
            kind="simulation",
            start=(datetime.now(UTC) - timedelta(seconds=2)).isoformat(),
            interval=120,
            count=1,
        )
        self.client = Mock()

    def test_recovery_resends_receipt_only(self):
        run_id = str(uuid4())

        def post(path, body):
            if body["action"] == "preview":
                return self.plan
            if body["action"] == "approve":
                return {"approved": body["approval"]}
            if body["action"] == "claim":
                return dict(run=run_id, due=self.plan["start"], fixture_event=None)
            raise ConnectionError()

        self.client.post.side_effect = post
        with (
            patch("builtins.input", return_value=self.key),
            patch(
                "python_agent.schedule.execute", return_value={"test": 1}
            ) as simulate,
        ):
            with self.assertRaises(ConnectionError):
                run(self.db, self.client, self.key, True)
            self.client.post.side_effect = None
            self.client.post.return_value = {"received": run_id}
            run(self.db, self.client, self.key)
            simulate.assert_called_once()
            self.assertEqual(self.client.post.call_args.args[1]["action"], "finish")

    def test_disallowed_action(self):
        self.client.post.return_value = dict(self.plan, kind="namespace")
        with self.assertRaises(ValueError):
            run(self.db, self.client, self.key, True)
