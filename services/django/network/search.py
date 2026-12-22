"""One bounded, verifiable search document per capture."""

from telemetry.search import Unavailable, call

from .models import CaptureSession


def document(capture):
    agent = capture.snapshot.interface.agent
    return {
        "workspace_id": agent.workspace_id,
        "agent_id": str(agent.pk),
        "capture_id": str(capture.pk),
        "flows": list(
            capture.flows.order_by("ordinal").values_list("metadata", flat=True)
        ),
    }


def index_capture(delivery):
    capture = (
        CaptureSession.objects.select_related("snapshot__interface__agent")
        .filter(snapshot__delivery=delivery)
        .first()
    )
    if capture:
        result = call(
            "PUT", f"/_doc/{capture.pk}?refresh=wait_for", document(capture), flows=True
        )
        if not isinstance(result, dict) or result.get("result") not in {
            "created",
            "updated",
        }:
            raise Unavailable("flow write not confirmed")


def retrieve(capture):
    expected = document(capture)
    filters = [
        {"term": {key: expected[key]}}
        for key in ("workspace_id", "agent_id", "capture_id")
    ]
    result = call(
        "POST",
        "/_search",
        {"query": {"bool": {"filter": filters}}, "size": 2, "timeout": "3s"},
        flows=True,
    )
    try:
        rows = result["hits"]["hits"]
        if (
            result["timed_out"]
            or result["_shards"]["failed"]
            or len(rows) != 1
            or rows[0]["_source"] != expected
        ):
            raise Unavailable("partial or mismatched capture")
        return rows[0]["_source"]["flows"]
    except (KeyError, TypeError, IndexError) as exc:
        raise Unavailable("invalid capture response") from exc
