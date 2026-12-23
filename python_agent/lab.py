"""Explicit operator workflow. No polling service or agent-side command interpreter."""

import argparse
import fcntl
import json
import os
import sqlite3
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

from .collector import get, open_state, put
from .lab_helper import Simulator, execute, isolated_cycle, result
from .lab_schema import INTERFACE, ORIGINAL, PROFILE, PROPOSED, STATES, bounds, outcome
from .network import read_json
from .network_schema import check, fields
from .transport import Client

PENDING = "lab.receipt"


def validate(plan, agent, key):
    fields(
        plan,
        "request_id agent_id interface backend profile original proposed cycles interval_seconds expires status",
    )
    check(
        plan["agent_id"] == agent
        and plan["request_id"] == key
        and plan["status"] in STATES
    )
    check(plan["profile"] == PROFILE and plan["interface"] == INTERFACE)
    check(plan["original"] == ORIGINAL and plan["proposed"] == PROPOSED)
    bounds(plan["backend"], plan["cycles"], plan["interval_seconds"])
    expires = datetime.fromisoformat(plan["expires"])
    check(
        expires.tzinfo == UTC and expires <= datetime.now(UTC) + timedelta(minutes=16)
    )
    return expires


def allowed(plan, policy):
    fields(policy, "request_id profile interface backend cycles interval_seconds")
    bounds(policy["backend"], policy["cycles"], policy["interval_seconds"])
    check(all(plan[k] == v for k, v in policy.items()))
    check(plan["status"] == "requested")


def call(db, client, key, action, **data):
    reply = client.post(f"network/changes/{key}/local/", dict(action=action, **data))
    validate(reply, get(db, "id"), key)
    return reply


def flush(db, client):
    raw = get(db, PENDING)
    check(raw)
    saved = json.loads(raw)
    key = saved.pop("request_id")
    # A killed child cannot supply a verified final reading. Never invent one.
    action = "finish" if "result" in saved else "abandon"
    if action == "finish" and saved["result"] is None:
        saved["result"] = result("interrupted")
    response = call(db, client, key, action, **saved)
    with db:
        db.execute("DELETE FROM settings WHERE key=? AND value=?", (PENDING, raw))
    return response


def cycle(db, client, key, plan, approval, number):
    check(not get(db, PENDING))
    receipt = dict(approval_id=approval, receipt=str(uuid4()), number=number)

    def persist(**phase):
        with db:
            put(
                db,
                PENDING,
                json.dumps(dict(**receipt, request_id=key, **phase)),
            )

    # Before start acknowledgement no local operation can have run.
    persist()
    started = call(db, client, key, "start", **receipt)
    check(started == dict(plan, status="running"))
    persist(result=None)
    if datetime.fromisoformat(plan["expires"]) <= datetime.now(UTC) + timedelta(
        seconds=32
    ):
        readings = result("preflight")
    else:
        # Restore happens entirely inside this function call, before any HTTP I/O.
        readings = (
            execute(Simulator()) if plan["backend"] == "simulator" else isolated_cycle()
        )
    try:
        outcome(readings)
    except (TypeError, ValueError):
        readings = result("interrupted")
    persist(result=readings)
    return flush(db, client)


def run(db, client, key, directory, approve, *, simulate_once=False):
    if get(db, PENDING):
        raise ValueError("Submit the previous receipt first")
    plan = call(db, client, key, "inspect")
    print(json.dumps(plan, indent=2))
    print(
        "Dry run. Only the disposable lab profile is permitted. Connectivity can be lost if isolation fails."
    )
    if not approve:
        return plan["status"]
    check(os.geteuid() != 0)
    check(plan["backend"] == "simulator" or sys.stdin.isatty())
    policy_path = directory / "lab-approval.json"
    if simulate_once:
        # Local interactive consent to the fixed in-memory profile only. Any
        # existing private policy still has to authorize this exact request.
        check(
            sys.stdin.isatty()
            and plan["backend"] == "simulator"
            and plan["cycles"] == 1
        )
        check(plan["status"] == "requested")
    if not simulate_once or os.path.lexists(policy_path):
        allowed(plan, read_json(policy_path, True))
    check(
        datetime.fromisoformat(plan["expires"])
        > datetime.now(UTC) + timedelta(seconds=32)
    )
    confirmation = f"APPROVE {plan['backend']} {key}"
    check(input(f"Type {confirmation} to approve locally: ") == confirmation)
    approval = str(uuid4())
    reply = call(
        db, client, key, "approve", approval_id=approval, operator=f"uid:{os.getuid()}"
    )
    check(reply == dict(plan, status="approved"))
    for number in range(1, plan["cycles"] + 1):
        if number > 1:
            time.sleep(plan["interval_seconds"])
            reply = call(db, client, key, "inspect")
            if reply["status"] != "approved":
                break
            check(reply == dict(plan, status="approved"))
        reply = cycle(db, client, key, plan, approval, number)
        print(f"Cycle {number} · {reply['status']}", flush=True)
        if reply["status"] != "approved":
            break
    return reply["status"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--state", type=Path, default=Path.home() / ".local/state/siem-agent"
    )
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--request", type=UUID)
    action.add_argument(
        "--recover", action="store_true", help="Retry a saved local receipt only"
    )
    approval = parser.add_mutually_exclusive_group()
    approval.add_argument("--approve", action="store_true")
    approval.add_argument(
        "--simulate-once",
        action="store_true",
        help="Confirm one fixed in-memory test at a local terminal",
    )
    args = parser.parse_args()
    approve = args.approve or args.simulate_once
    if approve and args.recover:
        parser.error("Recovery never runs a test")
    os.umask(0o077)
    if not (args.state / "state.sqlite3").is_file():
        parser.error("Use --state with the existing enrolled directory.")
    db = open_state(args.state)
    check(get(db, "token"))
    client = Client(get(db, "origin"), get(db, "token"))
    with os.fdopen(
        os.open(
            args.state / "lab.lock", os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600
        ),
        "w",
    ) as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.recover:
            state = flush(db, client)["status"]
            print("Recovered receipt · " + state)
        else:
            state = run(
                db,
                client,
                str(args.request),
                args.state,
                approve,
                simulate_once=args.simulate_once,
            )
    return int((approve or args.recover) and state not in ("restored", "cancelled"))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (
        EOFError,
        OSError,
        ValueError,
        KeyError,
        TypeError,
        OverflowError,
        sqlite3.Error,
        KeyboardInterrupt,
    ):
        sys.exit(
            "Check request, credentials, private approval, lock and deadline. Use --recover for a pending receipt."
        )
