"""Exercise explicit pins with synthetic inputs over loopback. Run the server first."""

import json
import math
import os
import secrets
import time
from http.client import HTTPConnection
from statistics import quantiles
from uuid import uuid4

from ml.artifacts import MODELS
from ml.common import FEATURE_VERSION, WINDOW


def sample(task):
    if task == "flow":
        return dict(
            kind="flow",
            event_id=str(uuid4()),
            duration=2,
            protocol="tcp",
            flag="SF",
            src_bytes=124,
            dst_bytes=580,
        )
    return dict(
        kind="window",
        events=[
            dict(
                observed_at_utc=f"2025-01-01T00:00:0{i}Z",
                event_id=str(uuid4()),
                kind="fixture",
                component="demo",
                message="synthetic entry",
            )
            for i in range(WINDOW)
        ],
    )


def probe():
    token = os.environ["SIEM_INFERENCE_TOKEN"]
    pins = json.loads(os.environ["SIEM_MODEL_PINS"])
    client = HTTPConnection("127.0.0.1", 8010, timeout=10)

    def request(path, payload=None, auth=True, expected=200):
        headers = {"Content-Type": "application/json"}
        if auth:
            headers["Authorization"] = "Bearer " + token
        client.request(
            "POST" if payload else "GET",
            path,
            json.dumps(payload) if payload else None,
            headers,
        )
        response = client.getresponse()
        data = json.loads(response.read())
        if response.status != expected:
            raise RuntimeError(
                f"Expected {expected} on {path}, received {response.status}"
            )
        return data

    try:
        request("/health", auth=False)
        request("/ready", auth=False, expected=401)
        if not pins or request("/ready")["models"] != pins:
            raise ValueError("Service differs from reviewed pins")
        timings = {}
        for name, pin in pins.items():
            task, score_type = MODELS[name]
            body = {
                "schema_version": "1",
                "feature_version": FEATURE_VERSION,
                "model_id": name,
                "model_version": pin,
                "sample": sample(task),
            }
            samples = []
            for i in range(24):
                start = time.perf_counter()
                result = request("/v1/score", body)
                if i >= 4:
                    samples.append((time.perf_counter() - start) * 1000)
                if (
                    result["model_version"] != pin
                    or result["score_type"] != score_type
                    or not math.isfinite(result["score"])
                    or result["exceeds_threshold"]
                    != (result["score"] >= result["threshold"])
                ):
                    raise ValueError("Invalid inference response")
            timings[name] = round(quantiles(samples, n=100, method="inclusive")[94], 3)
            request(
                "/v1/score",
                {**body, "model_version": secrets.token_hex(32)},
                expected=409,
            )
            request("/v1/score", body, auth=False, expected=401)
            request("/v1/score", {**body, "schema_version": "x"}, expected=422)
        return timings
    finally:
        client.close()


if __name__ == "__main__":
    print(
        json.dumps({"loopback_p95_ms": probe(), "warmups": 4, "trials": 20}, indent=2)
    )
