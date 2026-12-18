import argparse
import getpass
import os
import re
import sqlite3
import sys
import time
from pathlib import Path

from .collector import collect, get, open_state, put
from .transport import Client, sync


def main():
    parser = argparse.ArgumentParser(description="Read-only SIEM endpoint")
    parser.add_argument(
        "--state", type=Path, default=Path.home() / ".local/state/siem-agent"
    )
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--fixture", type=Path)
    source.add_argument("--auth-log", type=Path)
    source.add_argument("--enroll", metavar="SERVER_ORIGIN")
    source.add_argument("--identity", action="store_true")
    parser.add_argument("--watch", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    db = open_state(args.state)
    print("Agent", get(db, "id"))
    if args.identity:
        return 0
    if args.enroll:
        token = (
            getpass.getpass("Agent token: ")
            if sys.stdin.isatty()
            else sys.stdin.readline(128).strip()
        )
        if not re.fullmatch("[A-Za-z0-9_-]{43}", token):
            raise ValueError("Invalid enrollment")
        Client(args.enroll, token)
        with db:
            put(db, "origin", args.enroll)
            put(db, "token", token)
        print("Credential saved locally. Run once to verify the heartbeat.")
        return 0
    if not get(db, "token"):
        raise ValueError("Enroll this identity first")
    client = Client(get(db, "origin"), get(db, "token"))
    while True:
        try:
            if args.fixture or args.auth_log:
                collect(db, args.fixture or args.auth_log, args.fixture is not None)
            count = sync(db, client)
            print(f"Heartbeat confirmed, {count} events acknowledged", flush=True)
        except ConnectionError:
            print("Delivery unavailable. Queue retained.", file=sys.stderr)
            if not args.watch:
                return 1
        if not args.watch:
            return 0
        time.sleep(30)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, sqlite3.Error):
        sys.exit(
            "Check identity, credentials, input and server settings. No pending records discarded."
        )
