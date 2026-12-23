"""Opt-in Linux health samples. No process arguments, credentials or remote targets."""

import argparse
import json
import os
import random
import re
import sqlite3
import subprocess
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

from .collector import CAPACITY, collect, get, open_state, put
from .network import inventory, output, read_json
from .network_schema import NAME, addresses, check, fields, number, timestamp
from .transport import Client, sync

HEALTH_CAPACITY = 200
HEALTH_BATCH = 8
MAX_BACKOFF = 900


def ensure_queue(db):
    """Bounded FIFO buffer for offline health samples; migrates legacy single key."""
    with db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS health_pending (id TEXT PRIMARY KEY, body TEXT NOT NULL)"
        )
        legacy = get(db, "health.pending")
        if legacy:
            try:
                key = str(json.loads(legacy)["id"])
            except (ValueError, KeyError, TypeError):
                key = str(uuid4())
            db.execute(
                "INSERT OR IGNORE INTO health_pending VALUES (?, ?)", (key, legacy)
            )
            db.execute("DELETE FROM settings WHERE key='health.pending'")


def queue_depth(db):
    ensure_queue(db)
    return db.execute("SELECT COUNT(*) FROM health_pending").fetchone()[0]


def backoff_delay(interval, failures, *, jitter=0.0):
    """Exponential backoff capped at 8x interval or 900s, with bounded jitter."""
    base = (
        min(interval * (2 ** min(max(failures - 1, 0), 3)), MAX_BACKOFF)
        if failures > 0
        else interval
    )
    return round(base * (1.0 + max(0.0, min(jitter, 0.15))), 2)


def validate_router(report, name, observed):
    fields(report, "interface observed devices")
    check(report["interface"] == name)
    check(
        timedelta(0)
        <= observed - timestamp(report["observed"])
        <= timedelta(minutes=15)
    )
    devices = report["devices"]
    check(isinstance(devices, list) and len(devices) <= 64)
    check(
        all(
            isinstance(d, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _.-]{0,39}", d)
            for d in devices
        )
    )
    check(len(set(devices)) == len(devices))


def validate(doc):
    delivery = isinstance(doc, dict) and "delivery" in doc
    if delivery:
        fields(doc["delivery"], "queued previous")
        number(doc["delivery"]["queued"], 0, CAPACITY)
        check(doc["delivery"]["previous"] in ("unknown", "failed", "acknowledged"))
    fields(
        doc,
        "id observed cpu memory disk memory_bytes processes running connections interface link gateways signal_dbm rx_bytes tx_bytes connectivity latency_ms router"
        + (" delivery" if delivery else ""),
    )
    check(isinstance(doc["id"], str) and str(UUID(doc["id"])) == doc["id"])
    observed = timestamp(doc["observed"])
    for k in ("cpu", "memory", "disk"):
        check(type(doc[k]) in (float, int) and 0 <= doc[k] <= 100)
    for k in ("rx_bytes", "tx_bytes", "memory_bytes"):
        number(doc[k], 0, 2**53 - 1)
    number(doc["processes"])
    number(doc["running"], 0, doc["processes"])
    if doc["connections"] is not None:
        number(doc["connections"])
    name = doc["interface"]
    check(isinstance(name, str) and re.fullmatch(NAME, name))
    check(
        doc["link"]
        in (
            "up",
            "down",
            "unknown",
            "lowerlayerdown",
            "testing",
            "notpresent",
            "dormant",
        )
    )
    addresses(doc["gateways"])
    if doc["signal_dbm"] is not None:
        number(doc["signal_dbm"], -127, -1)
    check(doc["connectivity"] in ("disabled", "reached", "failed"))
    if doc["connectivity"] == "reached":
        number(doc["latency_ms"], 0, 5000)
    else:
        check(doc["latency_ms"] is None)
    if doc["router"] is not None:
        validate_router(doc["router"], name, observed)
    return observed


def wireless(name, path=Path("/proc/net/wireless")):
    try:
        for line in path.read_text().splitlines()[2:]:
            device, _, stats = line.partition(":")
            if device.strip() == name:
                dbm = int(float(stats.split()[2]))
                return dbm if -127 <= dbm < 0 else None
    except (OSError, ValueError, IndexError):
        pass
    return None


def connectivity(name, consent):
    if not consent:
        return "disabled", None
    start = time.monotonic()
    try:
        result = output(
            [
                "/usr/bin/curl",
                "-q",
                "--silent",
                "--max-time",
                "3",
                "--interface",
                "if!" + name,
                "--output",
                "/dev/null",
                "--write-out",
                "%{response_code}",
                "https://connectivitycheck.gstatic.com/generate_204",
            ],
            8,
        )
        if result == "204":
            return "reached", round((time.monotonic() - start) * 1000)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        pass
    return "failed", None


def sample(name, consent=False, export=None):
    import psutil

    link = inventory(name)
    io = psutil.net_io_counters(pernic=True, nowrap=False)[name]
    memory = psutil.virtual_memory()
    states = [p.info["status"] for p in psutil.process_iter(["status"])]
    try:
        established = sum(
            c.status == psutil.CONN_ESTABLISHED
            for c in psutil.net_connections(kind="tcp")
        )
    except (psutil.AccessDenied, OSError):
        established = None
    status, latency = connectivity(name, consent)
    doc = dict(
        id=str(uuid4()),
        cpu=psutil.cpu_percent(interval=0.25),
        memory=memory.percent,
        memory_bytes=memory.total,
        disk=psutil.disk_usage("/").percent,
        processes=len(states),
        running=states.count(psutil.STATUS_RUNNING),
        connections=established,
        interface=name,
        link=link["state"],
        gateways=link["gateways"],
        signal_dbm=wireless(name),
        rx_bytes=io.bytes_recv,
        tx_bytes=io.bytes_sent,
        connectivity=status,
        latency_ms=latency,
        router=read_json(export, True) if export else None,
        observed=datetime.now(UTC).isoformat(),
    )
    validate(doc)
    return doc


def enqueue_sample(db, generate):
    ensure_queue(db)
    with db:
        db.execute("BEGIN IMMEDIATE")
        count = db.execute("SELECT COUNT(*) FROM health_pending").fetchone()[0]
        if count >= HEALTH_CAPACITY:
            return False
        doc = generate()
        body = json.dumps(doc)
        db.execute(
            "INSERT OR IGNORE INTO health_pending VALUES (?, ?)",
            (str(doc["id"]), body),
        )
    return True


def send(db, client, generate=None):
    ensure_queue(db)
    if (
        generate is not None
        and not db.execute("SELECT 1 FROM health_pending LIMIT 1").fetchone()
    ):
        enqueue_sample(db, generate)
    row = db.execute(
        "SELECT id, body FROM health_pending ORDER BY rowid LIMIT 1"
    ).fetchone()
    if not row:
        return 60
    sample_id, body = row
    doc = json.loads(body)
    validate(doc)
    result = client.post(f"agents/{get(db, 'id')}/health/samples/", doc)
    check(isinstance(result, dict) and result.get("id") == doc["id"])
    interval = result.get("interval", 60)
    check(type(interval) is int and interval in (60, 300))
    with db:
        db.execute("DELETE FROM health_pending WHERE id=?", (sample_id,))
    return interval


def transfer(db, client, measure, *, buffer_new=False):
    ensure_queue(db)

    def generate():
        return dict(
            measure(),
            delivery={
                "queued": db.execute("SELECT COUNT(*) FROM pending").fetchone()[0],
                "previous": get(db, "health.delivery") or "unknown",
            },
        )

    try:
        # Persist each immutable sample before any network request.
        if (
            buffer_new
            or not db.execute("SELECT 1 FROM health_pending LIMIT 1").fetchone()
        ):
            enqueue_sample(db, generate)
        interval = 60
        for _ in range(HEALTH_BATCH):
            if not db.execute("SELECT 1 FROM health_pending LIMIT 1").fetchone():
                break
            interval = send(db, client)
        count = sync(db, client)
    except (ConnectionError, ValueError):
        with db:
            put(db, "health.delivery", "failed")
        raise
    with db:
        put(db, "health.delivery", "acknowledged")
    return interval, count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--state", type=Path, default=Path.home() / ".local/state/siem-agent"
    )
    parser.add_argument("--interface", required=True)
    parser.add_argument("--router-export", type=Path)
    parser.add_argument(
        "--check-internet",
        action="store_true",
        help="Consent to an HTTPS request to connectivitycheck.gstatic.com per sample",
    )
    parser.add_argument(
        "--watch",
        action="store_true",
        help="Sample every 1 or 5 minutes as set for this agent",
    )
    for option in ("auth", "system", "app"):
        parser.add_argument("--" + option + "-log", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    db = open_state(args.state)
    check(get(db, "token") and re.fullmatch(NAME, args.interface))
    client = Client(get(db, "origin"), get(db, "token"))
    interval = 60
    failures = 0
    while True:
        try:
            for path, source in (
                (args.auth_log, "linux.auth"),
                (args.system_log, "linux.system"),
                (args.app_log, "linux.app"),
            ):
                if path:
                    collect(db, path, False, source)
            interval, count = transfer(
                db,
                client,
                lambda: sample(args.interface, args.check_internet, args.router_export),
                buffer_new=True,
            )
            failures = 0
            print(f"Health acknowledged, {count} log entries acknowledged.", flush=True)
        except ConnectionError:
            failures += 1
            print("Offline. Retained pending data.", file=sys.stderr)
            if not args.watch:
                return 1
        if not args.watch:
            return 0
        time.sleep(backoff_delay(interval, failures, jitter=random.uniform(0, 0.15)))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (
        OSError,
        ValueError,
        TypeError,
        IndexError,
        KeyError,
        sqlite3.Error,
        subprocess.TimeoutExpired,
    ):
        sys.exit(
            "Check agent enrollment, interface, log permissions and router export."
        )
