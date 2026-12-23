"""Deliver bounded, version-pinned windows only to the private local service."""

import json
import math
import os
import re
from dataclasses import dataclass
from http.client import HTTPConnection, HTTPException

from .queue import BGL, IDENTITY, RULE, TRANSFORMER


class Unavailable(Exception):
    """Only controlled error strings may be exposed on the job status API."""


@dataclass(frozen=True)
class Result:
    score: float
    threshold: float
    score_type: str
    rationale: str
    unknown_tokens: int | None = None


def configured_version():
    value = os.getenv("SIEM_TRANSFORMER_VERSION", "")
    return value if re.fullmatch("[a-f0-9]{64}", value) else ""


def request_score(payload):
    return internal("score", payload)


def internal(operation, payload):
    if operation not in {"score", "embed", "investigate", "triage", "network-review"}:
        raise ValueError("Unknown inference operation")
    token = os.getenv("SIEM_INFERENCE_TOKEN", "")
    if len(token) < 32 or not token.isascii() or any(c.isspace() for c in token):
        raise Unavailable("Missing internal credential")
    try:
        port = int(os.getenv("SIEM_INFERENCE_PORT", "8010"))
    except ValueError as exc:
        raise Unavailable("Invalid inference port") from exc
    if not 1 <= port <= 65535:
        raise Unavailable("Invalid inference port")
    client = HTTPConnection(
        "127.0.0.1", port, timeout=8 if operation in {"score", "triage"} else 130
    )
    try:
        client.request(
            "POST",
            "/v1/" + operation,
            json.dumps(payload),
            {"Authorization": "Bearer " + token, "Content-Type": "application/json"},
        )
        response = client.getresponse()
        if response.status != 200:
            raise Unavailable(f"Inference HTTP {response.status}")
        limit = 131072 if operation == "embed" else 16384
        raw = response.read(limit + 1)
        if len(raw) > limit:
            raise Unavailable("Oversized inference response")
        return json.loads(raw)
    except (OSError, HTTPException, ValueError) as exc:
        raise Unavailable("Inference transport or response failure") from exc
    finally:
        client.close()


def score(job, records):
    if job.stream.detector == IDENTITY:
        change = job.last.identitysnapshot.change
        fields = change.fields
        if job.version == "network-rule-v2":
            matched = {"ip": "addresses", "mac": "mac"}
            planned = {matched[w.kind] for w in change.windows.all()}
            fields = [f for f in fields if f not in planned]
        return Result(
            len(fields),
            1,
            "changed_fields",
            f"Network change ({change.status}) · " + ", ".join(fields)
            if fields
            else "Matches a planned window",
        )
    if job.stream.detector == RULE:
        return Result(
            len(records),
            3,
            "failure_count",
            "Three authentication failures within five minutes",
        )
    if not job.version:
        raise Unavailable("Transformer version not configured")
    events = []
    for record in records:
        doc = record.document
        match = BGL.fullmatch(doc["event_type"])
        if not match or doc["source"] != "fixture":
            raise Unavailable("Incompatible evidence schema")
        events.append(
            {
                "event_id": str(record.event_id),
                "observed_at_utc": doc["observed_at_utc"],
                "kind": match[1],
                "component": match[2],
                "message": doc["message"],
            }
        )
    identity = {
        "schema_version": "1",
        "model_id": TRANSFORMER,
        "model_version": job.version,
        "feature_version": job.feature_version,
    }
    response = request_score(
        {**identity, "sample": {"kind": "window", "events": events}}
    )
    expected = {
        **identity,
        "event_ids": job.event_ids,
        "score_type": "mean_next_event_nll",
        "benchmark": "bgl-2k",
    }
    if not isinstance(response, dict) or any(
        response.get(k) != v for k, v in expected.items()
    ):
        raise Unavailable("Mismatched model, feature or evidence IDs")
    value = response.get("score")
    cutoff = response.get("threshold")
    unknown = response.get("unknown_tokens")
    if (
        not all(
            type(x) in (int, float) and 0 <= x < 1e12 and math.isfinite(x)
            for x in (value, cutoff)
        )
        or response.get("exceeds_threshold") is not (value >= cutoff)
        or type(unknown) is not int
        or not 0 <= unknown <= len(records)
    ):
        raise Unavailable("Invalid model output")
    return Result(
        value,
        cutoff,
        response["score_type"],
        "BGL replay · mean next-event surprise across seven predictions",
        unknown,
    )
