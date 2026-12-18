"""Shared immutable contracts for offline training and request-time transforms."""

import hashlib
import json
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().parent
FEATURE_VERSION = "flow5-bgl8-v1"
WINDOW = 8
PROTOCOLS = ("icmp", "tcp", "udp")
FLAGS = ("OTH", "REJ", "RSTO", "RSTOS0", "RSTR", "S0", "S1", "S2", "S3", "SF", "SH")
FLOW_FIELDS = ("duration", "protocol", "flag", "src_bytes", "dst_bytes")
SPECIAL = ("[PAD]", "[UNK]", "[MASK]")
SPLITS = ("train", "validation", "test")


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(value) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


def validate_features(features):
    """Reject an artifact trained with different column semantics even at the same width."""
    vocab = features["vocabulary"]
    stats = np.asarray([features["mean"], features["std"]], dtype=float)
    if (
        features["version"] != FEATURE_VERSION
        or tuple(features["flow_fields"]) != FLOW_FIELDS
        or tuple(features["protocols"]) != PROTOCOLS
        or tuple(features["flags"]) != FLAGS
        or features["window"] != WINDOW
        or tuple(vocab[:3]) != SPECIAL
        or len(set(vocab)) != len(vocab)
        or len(vocab) <= len(SPECIAL)
        or stats.shape != (2, 3)
        or not np.isfinite(stats).all()
        or (stats[1] <= 0).any()
    ):
        raise ValueError("Incompatible feature specification")


def flow_vector(
    duration: int, protocol: str, flag: str, src_bytes: int, dst_bytes: int
):
    if (
        protocol not in PROTOCOLS
        or flag not in FLAGS
        or min(duration, src_bytes, dst_bytes) < 0
    ):
        raise ValueError("Unknown or invalid connection fields")
    return [
        duration,
        src_bytes,
        dst_bytes,
        *[int(protocol == x) for x in PROTOCOLS],
        *[int(flag == x) for x in FLAGS],
    ]


def scale_flows(raw, features):
    matrix = np.array(raw, dtype=np.float64, copy=True)
    matrix[:, :3] = (np.log1p(matrix[:, :3]) - features["mean"]) / features["std"]
    return matrix.astype(np.float32)


def encode(windows, features):
    vocab = {v: i for i, v in enumerate(features["vocabulary"])}
    if any(len(row) != WINDOW for row in windows):
        raise ValueError("Expected exactly eight observations")
    return np.array(
        [[vocab.get(token, 1) for token in row] for row in windows], dtype=np.int64
    )


def histogram(tokens, features):
    size = len(features["vocabulary"])
    return (
        np.stack([np.bincount(row, minlength=size) for row in tokens]).astype(
            np.float32
        )
        / WINDOW
    )


def prepare(rows, features, task):
    if features["version"] != FEATURE_VERSION:
        raise ValueError("Incompatible preprocessor")
    if task == "flow":
        return scale_flows([flow_vector(**r) for r in rows], features)
    tokens = encode(rows, features)
    if task == "counts":
        return histogram(tokens, features)
    if task != "sequence":
        raise ValueError("Unknown task")
    return tokens


def signature(kind: str, component: str, message: str) -> str:
    """Hash the subsystem and first three alphabetic terms. Exclude level and alert tag."""
    import re

    words = re.findall(r"[a-z]+", message.lower())[:3]
    return digest(canonical([kind.lower(), component.lower(), words]))
