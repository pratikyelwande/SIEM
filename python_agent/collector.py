"""Bounded Linux file collector. SQLite is private endpoint state only."""

import hashlib
import json
import os
import re
import socket
import sqlite3
import stat
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4, uuid5

CAPACITY = 1000
BATCH = 8
SECRET = re.compile(
    r"(?i)(?:authorization|password|passwd|token|secret|api[_-]?key|cookie|bearer|private key)"
)
SQLI_PATTERN = re.compile(
    rb"(?i)(?:"
    rb"\b(?:sqli|sql[ _-]injection)\b"
    rb"|\bunion\s+(?:all\s+)?select\b"
    rb"|(?:'|%27)\s*(?:or|and)\s+(?:'?\d+'?\s*=\s*'?\d+'?|\btrue\b)"
    rb"|;\s*(?:drop|alter|delete|insert|update)\s+(?:table|from|into)\b"
    rb"|\b(?:sleep|pg_sleep|benchmark|waitfor\s+delay)\s*\("
    rb"|\binformation_schema\."
    rb")"
)


def open_state(directory: Path):
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = directory.lstat()
    if (
        not stat.S_ISDIR(info.st_mode)
        or info.st_uid != os.getuid()
        or info.st_mode & 0o077
    ):
        raise ValueError("Use a private 0700 state directory")
    path = directory / "state.sqlite3"
    if path.is_symlink():
        raise ValueError("Refusing symlink")
    db = sqlite3.connect(path)
    path.chmod(0o600)
    with db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY,value TEXT NOT NULL)"
        )
        db.execute(
            "CREATE TABLE IF NOT EXISTS pending (id TEXT PRIMARY KEY,body TEXT NOT NULL)"
        )
        db.execute("INSERT OR IGNORE INTO settings VALUES ('id',?)", (str(uuid4()),))
    return db


def get(db, key):
    row = db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row[0] if row else None


def put(db, key, value):
    db.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (key, value))


def auth_type(text):
    # Match a daemon record prefix before redacting the message. Do not infer
    # an outcome from unstructured user-supplied text elsewhere in a line.
    match = re.match(
        r"(?:(?:[A-Za-z]{3}\s+\d{1,2} \d{2}:\d{2}:\d{2}|\d{4}-\d{2}-\d{2}T\S+) [\w.-]+ )?"
        r"sshd(?:-session)?(?:\[\d+\])?: (Failed|Accepted) (?:password|publickey|keyboard-interactive(?:/pam)?) for ",
        text,
    )
    if not match:
        return "auth.log"
    return "auth.failure" if match[1] == "Failed" else "auth.success"


def parse(raw, fixture):
    text = raw.decode("utf-8").strip()
    if fixture:
        row = json.loads(text)
        if (
            not isinstance(row, dict)
            or set(row) != {"observed_at_utc", "event_type", "severity", "message"}
            or not all(isinstance(v, str) for v in row.values())
        ):
            raise ValueError("Malformed fixture")
        when = row["observed_at_utc"]
        if (
            not when.endswith("Z")
            or datetime.fromisoformat(when).tzinfo is None
            or row["severity"] not in {"info", "warning", "error", "critical"}
            or not re.fullmatch(r"[a-zA-Z0-9_.-]{1,64}", row["event_type"])
        ):
            raise ValueError("Invalid fixture fields")
        row["attributes"] = {"time_basis": "fixture"}
    else:
        row = {
            "observed_at_utc": datetime.now(UTC).isoformat(),
            "event_type": auth_type(text),
            "severity": "info",
            "message": text,
            "attributes": {
                "host": socket.gethostname()[:128],
                "time_basis": "collector",
            },
        }
    if not 0 < len(row["message"].strip()) <= 2048 or "\x00" in row["message"]:
        raise ValueError("Invalid message")
    if SECRET.search(row["message"]):
        row["message"] = "[redacted]"
    return row


def collect(db, path: Path, fixture: bool, source="linux.auth"):
    """Commit events and next byte offset together, never advancing past unsaved bytes."""
    if not path.is_file() or path.is_symlink():
        raise ValueError("Expected a regular file")
    if source not in ("linux.auth", "linux.system", "linux.app"):
        raise ValueError("Unsupported log type")
    source = "fixture" if fixture else source
    key = "cursor:" + source + ":" + str(path.resolve())
    identity = UUID(get(db, "id"))
    with path.open("rb") as stream, db:
        db.execute("BEGIN IMMEDIATE")
        info = os.fstat(stream.fileno())
        file_id = f"{info.st_dev}:{info.st_ino}"
        saved = json.loads(get(db, key) or "{}")
        offset = saved.get("offset", 0)
        if saved.get("file") != file_id or info.st_size < offset:
            offset = 0
            saved = {}
        generation = saved.get("generation") or str(uuid4())
        stream.seek(offset)
        room = CAPACITY - db.execute("SELECT COUNT(*) FROM pending").fetchone()[0]
        for _ in range(min(room, 100)):
            position = stream.tell()
            raw = stream.readline(16385)
            if not raw:
                break
            if len(raw) > 16384:
                raise ValueError("Oversized input line")
            if not raw.endswith(b"\n") and not fixture:
                break
            if source in ("linux.system", "linux.app"):
                # Keep only severity metadata, even when arbitrary logs contain secrets.
                match = re.search(rb"(?i)\b(critical|fatal|error|warn(?:ing)?)\b", raw)
                level = match[1].decode("ascii").lower() if match else "info"
                severity = {"fatal": "critical", "warn": "warning"}.get(level, level)
                sqli = source == "linux.app" and bool(SQLI_PATTERN.search(raw))
                row = dict(
                    observed_at_utc=datetime.now(UTC).isoformat(),
                    event_type="app.sql_signal" if sqli else source + ".entry",
                    severity=severity,
                    message=source + " " + severity + " entry",
                    attributes={
                        "time_basis": "collector",
                        "signal_class": "sql_pattern",
                    }
                    if sqli
                    else {"time_basis": "collector"},
                )
            else:
                row = parse(raw, fixture)
            origin = "fixture" if fixture else generation
            event_id = str(
                uuid5(
                    identity, f"{origin}:{position}:{hashlib.sha256(raw).hexdigest()}"
                )
            )
            row.update(
                source=source,
                event_id=event_id,
                parser_version="linux-file-1" if fixture else "linux-file-2",
                schema_version="1",
            )
            db.execute(
                "INSERT OR IGNORE INTO pending VALUES (?,?)",
                (event_id, json.dumps(row)),
            )
            offset = stream.tell()
        put(
            db,
            key,
            json.dumps({"file": file_id, "offset": offset, "generation": generation}),
        )


def pending(db):
    return [
        json.loads(row[0])
        for row in db.execute(
            "SELECT body FROM pending ORDER BY rowid LIMIT ?", (BATCH,)
        )
    ]


def acknowledge(db, events, reply):
    if (
        not isinstance(reply, dict)
        or any(
            type(reply.get(k)) is not int or reply[k] < 0
            for k in ("accepted", "duplicates")
        )
        or reply["accepted"] + reply["duplicates"] != len(events)
    ):
        raise ValueError("Unconfirmed delivery")
    with db:
        db.executemany(
            "DELETE FROM pending WHERE id=?", [(e["event_id"],) for e in events]
        )
