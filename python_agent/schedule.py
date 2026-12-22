"""A local operator approves an immutable finite schedule, then runs this worker."""

import argparse
import fcntl
import json
import os
import re
import sqlite3
import subprocess
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID, uuid4

from .collector import get, open_state, put
from .lab_helper import Simulator, execute
from .network import flush, prepare
from .network_schema import NAME, check, fields, number
from .transport import Client


def verify(plan, db, key):
    fields(plan, "id agent interface name source kind start count interval")
    check(plan["id"] == key and plan["agent"] == get(db, "id"))
    check(str(UUID(plan["interface"])) == plan["interface"])
    check(
        re.fullmatch(NAME, plan["name"])
        and plan["source"] in ("linux.network", "fixture")
    )
    check(plan["kind"] in ("inventory", "simulation"))
    number(plan["count"], 1, 24)
    number(plan["interval"], 120, 86400)
    check(datetime.fromisoformat(plan["start"]).utcoffset() == timedelta(0))


def run(db, client, key, approve=False):
    path = f"network/schedules/{key}/local/"
    store = "schedule." + key
    saved = get(db, store)
    local = json.loads(saved) if saved else None
    if not local:
        plan = client.post(path, {"action": "preview"})
        verify(plan, db, key)
        print(json.dumps(plan, indent=2))
        if not approve:
            return False
        check(input("Approve locally by typing the schedule UUID: ").strip() == key)
        local = dict(
            plan=plan,
            approval=str(uuid4()),
            operator=f"uid:{os.getuid()}",
            origin=get(db, "origin"),
        )
        with db:
            put(db, store, json.dumps(local))
    plan = local["plan"]
    verify(plan, db, key)
    check(
        local["origin"] == get(db, "origin")
        and local["operator"] == f"uid:{os.getuid()}"
    )
    auth = local["approval"]
    if not local.get("approved"):
        reply = client.post(
            path,
            dict(
                action="approve", approval=auth, operator=local["operator"], plan=plan
            ),
        )
        if reply == {"done": True}:
            return False
        check(reply == {"approved": auth})
        local["approved"] = True
        with db:
            put(db, store, json.dumps(local))
    receipt = get(db, store + ".receipt")
    if not receipt:
        reply = client.post(path, dict(action="claim", approval=auth, plan=plan))
        if reply == {"done": True}:
            return False
        if reply == {"wait": True}:
            return True
        fields(reply, "run due fixture_event")
        run_id = str(UUID(reply["run"]))
        due = datetime.fromisoformat(reply["due"])
        elapsed = (due - datetime.fromisoformat(plan["start"])).total_seconds()
        check(elapsed in range(0, plan["count"] * plan["interval"], plan["interval"]))
        check(timedelta(0) <= datetime.now(UTC) - due < timedelta(seconds=30))
        # Reserve before any work, including a crash before result persistence.
        with db:
            db.execute("BEGIN IMMEDIATE")
            occurrence = store + "." + due.isoformat()
            check(not get(db, occurrence))
            put(db, occurrence, run_id)
        try:
            if plan["kind"] == "simulation":
                result = execute(Simulator())
            elif plan["source"] == "fixture":
                # A replay checks an existing receipt. Never read a real link here.
                result = dict(event=str(UUID(reply["fixture_event"])))
            else:
                check(not get(db, "network.pending"))
                args = SimpleNamespace(
                    interface=plan["name"],
                    fixture=None,
                    lab_route=False,
                    lab_export=None,
                    public_egress=False,
                )
                prepare(db, args, observation_id=run_id)
                result = dict(event=run_id)
        except (OSError, ValueError, KeyError, subprocess.TimeoutExpired):
            result = {"failed": True}
        receipt = json.dumps(
            dict(action="finish", approval=auth, run=run_id, result=result)
        )
        with db:
            put(db, store + ".receipt", receipt)
    body = json.loads(receipt)
    if body["result"].get("event") == body["run"] and get(db, "network.pending"):
        check(json.loads(get(db, "network.pending"))["observation_id"] == body["run"])
        flush(db, client)
    check(client.post(path, body) == {"received": body["run"]})
    with db:
        db.execute("DELETE FROM settings WHERE key=?", (store + ".receipt",))
    print("Scheduled receipt acknowledged.")
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--state", type=Path, default=Path.home() / ".local/state/siem-agent"
    )
    parser.add_argument("--schedule", type=UUID, required=True)
    parser.add_argument("--approve", action="store_true")
    parser.add_argument("--watch", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    db = open_state(args.state)
    check(get(db, "token"))
    client = Client(get(db, "origin"), get(db, "token"))
    with open(args.state / (str(args.schedule) + ".lock"), "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        while run(db, client, str(args.schedule), args.approve) and args.watch:
            time.sleep(10)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, KeyError, sqlite3.Error, EOFError):
        sys.exit("Check schedule, local consent, clock, enrollment and saved receipts.")
