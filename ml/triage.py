"""Dependency-free incident features, split and release policy shared by the worker and inference."""

import hashlib
import json
import os
import re
import stat
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from statistics import mean, pstdev

FAMILIES = ("logistic", "mlp", "autoencoder", "lstm", "transformer")
FEATURES = "incident-window-v1"
SPLIT = "time-frozen-v1"
LOCAL_SPLIT = "time-host-frozen-v2"
LABELS = "resolved-consensus-v1"
POLICY = dict(
    version="triage-gates-v2",
    seed=31415,
    epochs=24,
    min_rows=80,
    min_fresh=16,
    min_class=3,
    min_normal=16,
    min_f1=0.65,
    min_recall=0.6,
    max_fpr=0.25,
    max_regression=0.03,
    max_latency_ms=100,
    max_rss_mb=1536,
    drift_threshold=0.5,
    seconds=180,
    quota_mb=128,
)
MAX_ROWS = 2000
MAX_FILE = 4 * 1024**2
PROBE = dict(x=[2, 6, 60], tokens=[1, 3, 5, 8])


def require(ok):
    if not ok:
        raise ValueError("Incompatible managed model data")


def encode(obj):
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def digest(obj):
    return hashlib.sha256(encode(obj)).hexdigest()


def checked_sample(sample):
    require(isinstance(sample, dict) and set(sample) == {"x", "tokens"})
    x, t = sample["x"], sample["tokens"]
    require(isinstance(x, list) and len(x) == 3 and all(type(v) is int for v in x))
    require(1 <= x[0] <= 32 and x[0] <= x[1] <= 96 and 0 <= x[2] < 1800)
    require(
        isinstance(t, list) and len(t) == x[0] + 2 and all(type(v) is int for v in t)
    )
    require(
        t[0] in (1, 2)
        and t[1] == 3
        and t[-1] == 8
        and all(4 <= v <= 7 for v in t[2:-1])
    )
    return sample


def features(source, times, evidence_count):
    require(
        source in ("linux.auth", "linux.network")
        and 0 < len(times) <= 32
        and times == sorted(times)
    )
    tokens = [1 if source == "linux.auth" else 2, 3]
    for a, b in zip(times, times[1:], strict=False):
        gap = b - a
        tokens.append(4 if gap < 10 else 5 if gap <= 60 else 6 if gap <= 300 else 7)
    return checked_sample(
        dict(
            x=[len(times), evidence_count, int(times[-1] - times[0])],
            tokens=tokens + [8],
        )
    )


def fixture(count):
    """Synthetic streams are segregated from local workspaces and never become incident labels."""
    require(80 <= count <= MAX_ROWS)
    rows = []
    for i in range(count):
        at = 1704067200 + i * 3600
        y = i % 2
        n = 1 + (i // 2) % 3 if not y else 6 + (i // 2) % 4
        gap = (100 + i % 7) if not y else (3 + i % 3)
        sample = features("linux.auth", [at + j * gap for j in range(n)], 3 * n)
        rows.append(
            dict(
                key=digest(["fixture", i]),
                host=digest(["host", i // 2 % 3])[:16],
                at=at,
                y=y,
                normal=not bool(y),
                sample=sample,
            )
        )
    return rows


class Skip(Exception):
    """A visible data gate, distinct from infrastructure failure."""


def validate(rows):
    if len(rows) > MAX_ROWS:
        raise Skip("Review window exceeds the snapshot limit")
    seen = set()
    last = 0
    for r in rows:
        require(set(r) == {"key", "host", "at", "y", "normal", "sample"})
        require(
            type(r["at"]) is int
            and last <= r["at"] <= int(datetime.now(UTC).timestamp())
        )
        last = r["at"]
        require(
            re.fullmatch("[0-9a-f]{64}", r["key"])
            and re.fullmatch("[0-9a-f]{16}", r["host"])
        )
        require(
            type(r["y"]) is int
            and r["y"] in (0, 1)
            and type(r["normal"]) is bool
            and not (r["normal"] and r["y"])
        )
        checked_sample(r["sample"])
        if r["key"] in seen:
            raise Skip("Duplicate evidence or incident")
        seen.add(r["key"])


def drift(rows):
    if len(rows) < 2 * POLICY["min_fresh"]:
        return dict(
            status="insufficient",
            shift=None,
            features=[],
            threshold=POLICY["drift_threshold"],
        )
    n = max(POLICY["min_fresh"], len(rows) // 5)
    deltas = []
    for i in range(3):
        values = [r["sample"]["x"][i] for r in rows]
        ref = values[:-n]
        deltas.append(
            round(abs(mean(values[-n:]) - mean(ref)) / max(pstdev(ref), 1), 6)
        )
    shift = max(deltas)
    return dict(
        status="shift" if shift >= POLICY["drift_threshold"] else "stable",
        shift=shift,
        features=deltas,
        threshold=POLICY["drift_threshold"],
    )


def partition(rows, family, frozen, cutoff, *, separate_hosts=False):
    validate(rows)
    if len(rows) < POLICY["min_rows"]:
        raise Skip("Need at least 80 verified incidents")
    # All incidents at a timestamp stay together. An earlier release's fixed
    # holdout never enters a future training, tuning or fresh partition.
    if frozen:
        held = set(frozen)
        if not held.issubset({r["key"] for r in rows}):
            raise Skip("Frozen evidence or feedback changed")
    else:
        a, b = rows[len(rows) // 2]["at"], rows[13 * len(rows) // 20]["at"]
        held = {r["key"] for r in rows if a <= r["at"] < b}
    fixed = [r for r in rows if r["key"] in held]
    remaining = [r for r in rows if r["key"] not in held]
    boundary = max(cutoff + 1, rows[-max(POLICY["min_fresh"], len(rows) // 5)]["at"])
    fresh = [r for r in remaining if r["at"] >= boundary]
    older = [r for r in remaining if r["at"] < boundary]
    if separate_hosts:
        # Reserve whole hosts from the initial time block, independently of labels.
        # Frozen evidence determines the same host set on every subsequent run.
        candidates = sorted({r["host"] for r in fixed})
        reserved = set(
            candidates if frozen else candidates[: max(1, len(candidates) // 3)]
        )
        if not fixed or not reserved:
            raise Skip("No eligible held-out hosts")
        start = fixed[0]["at"]
        fixed = [r for r in fixed if r["host"] in reserved]
        older = [r for r in older if r["host"] not in reserved and r["at"] < start]
        fresh = [
            r for r in fresh if r["host"] in reserved and r["at"] > fixed[-1]["at"]
        ]
        if len(fresh) < POLICY["min_fresh"] or len(older) < 40:
            raise Skip(
                "Need earlier training hosts and 16 later reviews on separate held-out hosts"
            )
    if len(fresh) < POLICY["min_fresh"] or len(older) < 40:
        raise Skip(
            "Need 16 new chronological validation incidents and enough earlier reviews"
        )
    tune_at = older[3 * len(older) // 4]["at"]
    parts = dict(
        train=[r for r in older if r["at"] < tune_at],
        tune=[r for r in older if r["at"] >= tune_at],
        holdout=fixed,
        fresh=fresh,
    )
    for name, part in parts.items():
        if (
            len(part) < (24 if name == "train" else 10)
            or min(sum(r["y"] == c for r in part) for c in (0, 1)) < POLICY["min_class"]
        ):
            raise Skip("Insufficient class coverage in " + name)
        if len({r["host"] for r in part}) > 64:
            raise Skip("More than 64 host groups in " + name)
    if (
        family == "autoencoder"
        and sum(r["normal"] for r in parts["train"]) < POLICY["min_normal"]
    ):
        raise Skip("Need at least 16 independently curated normal training windows")
    return parts


def decision(metrics, champion, rss):
    reasons = []
    if not 0 < rss <= POLICY["max_rss_mb"]:
        reasons.append("memory budget")
    for name in ("holdout", "fresh"):
        m = metrics[name]
        checks = {
            "rule baseline": m["macro_f1"] < m.get("rule_f1", 0),
            "macro F1": m["macro_f1"] < POLICY["min_f1"],
            "recall": m["recall"] < POLICY["min_recall"],
            "false positive rate": m["fpr"] > POLICY["max_fpr"],
            "latency": m["p95_ms"] > POLICY["max_latency_ms"],
        }
        if champion:
            base = champion[name]
            tol = POLICY["max_regression"]
            checks["champion regression"] = (
                any(m[k] + tol < base[k] for k in ("macro_f1", "recall"))
                or m["fpr"] > base["fpr"] + tol
            )
        reasons.extend(
            name + " · " + label for label, failed in checks.items() if failed
        )
    return reasons


def root():
    directory = Path(os.environ["SIEM_TRAINING_ROOT"])
    require(directory.is_absolute())
    directory.mkdir(exist_ok=True, mode=0o700)
    info = directory.lstat()
    require(
        stat.S_ISDIR(info.st_mode)
        and info.st_uid == os.getuid()
        and not info.st_mode & 0o077
    )
    return directory


def load(key):
    require(re.fullmatch("[0-9a-f]{64}", key))
    with os.fdopen(
        os.open(root() / key, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb"
    ) as f:
        info = os.fstat(f.fileno())
        require(
            stat.S_ISREG(info.st_mode)
            and info.st_uid == os.getuid()
            and not info.st_mode & 0o077
        )
        raw = f.read(MAX_FILE + 1)
    require(len(raw) <= MAX_FILE and hashlib.sha256(raw).hexdigest() == key)
    return json.loads(raw)


def store(obj):
    path = root()
    raw = encode(obj)
    require(len(raw) <= MAX_FILE)
    key = hashlib.sha256(raw).hexdigest()
    if not (path / key).exists():
        if (
            sum(p.lstat().st_size for p in path.iterdir()) + len(raw)
            > POLICY["quota_mb"] * 1024**2
        ):
            raise OSError("Managed store quota")
        with tempfile.NamedTemporaryFile(dir=path) as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
            os.link(f.name, path / key)
    require(load(key) == obj)
    return key


def snapshot(workspace, source, family, parts):
    require(source in ("local", "synthetic") and family in FAMILIES)
    rows = [r for g in parts.values() for r in g]
    splits = {
        k: dict(
            digest=digest(group),
            n=len(group),
            positive=sum(r["y"] for r in group),
            hosts=len({r["host"] for r in group}),
            start=group[0]["at"],
            end=group[-1]["at"],
        )
        for k, group in parts.items()
    }
    return dict(
        manifest=dict(
            workspace=workspace,
            source=source,
            family=family,
            features=FEATURES,
            labels=LABELS,
            split=LOCAL_SPLIT if source == "local" else SPLIT,
            config=POLICY,
            rows=len(rows),
            splits=splits,
            license="Generated fixture only"
            if source == "synthetic"
            else "Workspace-admin-authorized internal use",
            provenance="generator-v1"
            if source == "synthetic"
            else "Reviewed Linux incidents",
        ),
        parts=parts,
    )
