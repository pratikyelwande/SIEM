"""The complete vocabulary of isolated configuration tests. No target inputs."""

from .network_schema import check, fields, number

INTERFACE = "siemlab0"
PROFILE = "isolated-static-v1"
BACKENDS = ("simulator", "namespace")
ORIGINAL = {"address": "10.203.0.10/24", "mac": "02:00:00:00:09:10", "mode": "static"}
PROPOSED = {"address": "10.203.0.11/24", "mac": "02:00:00:00:09:11", "mode": "static"}
STATES = (
    "requested",
    "approved",
    "running",
    "cancel_requested",
    "cancelled",
    "expired",
    "failed",
    "restore_required",
    "restored",
)
ACTIVE = ("requested", "approved", "running", "cancel_requested", "restore_required")


def bounds(backend, cycles, interval):
    check(backend in BACKENDS)
    number(cycles, 1, 3)
    number(interval, 5, 30)


def outcome(result):
    """Derive outcomes from all three readings, never a success flag."""
    fields(result, "before observed after error elapsed_ms")
    number(result["elapsed_ms"], 0, 60000)
    check(
        result["error"]
        in ("", "preflight", "verification", "interrupted", "restore", "timeout")
    )
    check(
        all(
            result[key] in (None, ORIGINAL, PROPOSED)
            for key in ("before", "observed", "after")
        )
    )
    if result["error"] == "preflight":
        check(result["observed"] is None and result["before"] == result["after"])
        return "failed", "not_started"
    if result["after"] != ORIGINAL or result["before"] != ORIGINAL:
        return "restore_required", "unverified"
    if result["observed"] != PROPOSED or result["error"]:
        return "failed", "verified"
    return "restored", "verified"
