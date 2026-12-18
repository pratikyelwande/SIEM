"""Verify sources, partition independent samples, then fit the training transforms."""

import argparse
import gzip
import json
from collections import Counter
from pathlib import Path
from urllib.request import urlopen

import numpy as np

from .common import (
    BASE,
    FEATURE_VERSION,
    FLAGS,
    FLOW_FIELDS,
    PROTOCOLS,
    SPECIAL,
    SPLITS,
    WINDOW,
    canonical,
    digest,
    encode,
    flow_vector,
    histogram,
    scale_flows,
    signature,
    validate_features,
    write_json,
)

SOURCES = json.loads((BASE / "datasets/sources.json").read_text())
ATTACKS = set(
    "back buffer_overflow ftp_write guess_passwd imap ipsweep land loadmodule multihop neptune nmap normal perl phf pod portsweep rootkit satan smurf spy teardrop warezclient warezmaster".split()
)


def acquire(root: Path, fetch: bool = False):
    root.mkdir(parents=True, exist_ok=True)
    for filename, source in SOURCES.items():
        path = root / filename
        if not path.exists() and fetch:
            with urlopen(source["url"], timeout=60) as response:
                content = response.read(4_000_000)
            if digest(content) != source["sha256"]:
                raise ValueError(f"Unexpected download for {filename}")
            with path.open("xb") as dest:
                dest.write(content)
        if (
            not path.is_file()
            or path.stat().st_size > 4_000_000
            or digest(path.read_bytes()) != source["sha256"]
        ):
            raise ValueError(
                f"Missing or altered {filename}. Check sources.json and use --fetch for absent files."
            )


def partition(key):
    bucket = int(digest(canonical(key))[:12], 16) % 10
    return "train" if bucket < 6 else "validation" if bucket < 8 else "test"


def read_flows(path):
    # Keep the first observation of each input signature regardless of label.
    unique = {}
    ambiguous = set()
    with gzip.open(path, "rt", encoding="ascii") as stream:
        for index, row in enumerate(stream):
            fields = row.rstrip().split(",")
            label = fields[-1].removesuffix(".")
            if len(fields) != 42 or label not in ATTACKS:
                raise ValueError(f"Malformed KDD record {index}")
            key = (int(fields[0]), fields[1], fields[3], int(fields[4]), int(fields[5]))
            original = unique.setdefault(key, (index, label))
            if (original[1] == "normal") != (label == "normal"):
                ambiguous.add(key)
    groups = {name: [] for name in SPLITS}
    for key, (idx, label) in unique.items():
        groups[partition(key)].append((idx, flow_vector(*key), label))
    return groups, {
        "source_rows": index + 1,
        "retained": len(unique),
        "conflicting_binary_signatures": len(ambiguous),
    }


def read_windows(path):
    events = []
    for line in path.read_text().splitlines():
        # tag, timestamp, date, node, full time, node, type, component, level, message
        fields = line.split(maxsplit=9)
        if len(fields) != 10:
            raise ValueError("Malformed BGL record")
        events.append(
            (
                int(fields[1]),
                fields[0] != "-",
                signature(fields[6], fields[7], fields[9]),
            )
        )
    if len(events) != 2000 or any(
        a[0] > b[0] for a, b in zip(events, events[1:], strict=False)
    ):
        raise ValueError("Unexpected BGL length or event order")
    windows = []
    for i in range(0, len(events), WINDOW):
        chunk = events[i : i + WINDOW]
        first = next((t for t, alert, _ in chunk if alert), None)
        end = chunk[-1][0]
        windows.append(
            (
                i,
                [s for _, _, s in chunk],
                int(first is not None),
                end - first if first is not None else -1,
                end,
            )
        )
    return dict(
        zip(SPLITS, (windows[:150], windows[150:200], windows[200:]), strict=True)
    )


def fit_features(flow_training, window_training):
    logged = np.log1p(np.array([x[:3] for _, x, _ in flow_training], dtype=np.float64))
    vocab = sorted({token for _, row, *_ in window_training for token in row})
    return {
        "version": FEATURE_VERSION,
        "flow_fields": FLOW_FIELDS,
        "protocols": PROTOCOLS,
        "flags": FLAGS,
        "mean": logged.mean(0).tolist(),
        "std": np.maximum(logged.std(0), 1e-8).tolist(),
        "vocabulary": [*SPECIAL, *vocab],
        "window": WINDOW,
    }


def build(root, out):
    acquire(root)
    flows, summary = read_flows(root / "kdd.gz")
    windows = read_windows(root / "bgl.log")
    features = fit_features(flows["train"], windows["train"])
    manifest = {
        "version": "split-v1",
        "source_hashes": {k: v["sha256"] for k, v in SOURCES.items()},
        "feature_hash": digest(canonical(features)),
        "flows": summary,
        "algorithm": "First signature per KDD 5-tuple, SHA256 mod 10 (6/2/2). BGL chronological 150/50/50 disjoint windows of 8.",
        "splits": {},
    }
    arrays = {}
    for name in SPLITS:
        f = flows[name]
        w = windows[name]
        tokens = encode([row[1] for row in w], features)
        arrays[name + "_flow"] = scale_flows([row[1] for row in f], features)
        arrays[name + "_flow_y"] = np.array([int(row[2] != "normal") for row in f])
        arrays[name + "_sequence"] = tokens
        arrays[name + "_counts"] = histogram(tokens, features)
        arrays[name + "_log_y"] = np.array([row[2] for row in w])
        arrays[name + "_delay"] = np.array([row[3] for row in w])
        arrays[name + "_ends"] = np.array([row[4] for row in w])
        arrays[name + "_flow_ids"] = np.array([row[0] for row in f])
        arrays[name + "_log_ids"] = np.array([row[0] for row in w])
        manifest["splits"][name] = {
            "flows": len(f),
            "labels": dict(Counter(row[2] for row in f)),
            "windows": len(w),
            "alert_windows": int(arrays[name + "_log_y"].sum()),
            "first_row": w[0][0],
            "last_row": w[-1][0] + WINDOW - 1,
            "unknown_tokens": int((tokens == 1).sum()),
            "observed_end_days": len(set(arrays[name + "_ends"] // 86400)),
        }
    manifest["array_hashes"] = {k: digest(v.tobytes()) for k, v in arrays.items()}
    out.mkdir(parents=True, exist_ok=False)
    np.savez_compressed(out / "samples.npz", **arrays)
    write_json(out / "features.json", features)
    write_json(out / "split.json", manifest)
    print("Dataset fingerprint", digest(canonical(manifest)))
    print(json.dumps(manifest["splits"]))


def load(root: Path):
    meta = json.loads((root / "split.json").read_text())
    features = json.loads((root / "features.json").read_text())
    validate_features(features)
    if (
        meta["version"] != "split-v1"
        or features["version"] != FEATURE_VERSION
        or digest(canonical(features)) != meta["feature_hash"]
        or meta["source_hashes"] != {k: v["sha256"] for k, v in SOURCES.items()}
    ):
        raise ValueError("Invalid dataset or feature contract")
    with np.load(root / "samples.npz", allow_pickle=False) as archive:
        data = dict(archive)
    if {k: digest(v.tobytes()) for k, v in data.items()} != meta["array_hashes"]:
        raise ValueError("Data checksum mismatch")
    return data, features, digest(canonical(meta))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=Path(".local/data"))
    parser.add_argument(
        "--fetch", action="store_true", help="Fetch missing pinned research data only"
    )
    parser.add_argument("--out", type=Path, default=Path(".local/split-v1"))
    args = parser.parse_args()
    acquire(args.source, args.fetch)
    build(args.source, args.out)
