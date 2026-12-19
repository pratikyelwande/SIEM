import base64
import json
import os
import re
import ssl
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured


class Unavailable(Exception):
    """Never forward raw search errors or credentials to the caller."""


def call(method, path="", body=None, *, knowledge=False, flows=False):
    url = urlsplit(os.getenv("OPENSEARCH_URL", "https://127.0.0.1:9200"))
    if flows:
        index = os.getenv("OPENSEARCH_FLOW_INDEX", "siem-flows-v1")
        prefix = "siem-flows-"
    elif knowledge:
        index = os.getenv("OPENSEARCH_KNOWLEDGE_INDEX", "siem-knowledge-v1")
        prefix = "siem-knowledge-"
    else:
        index = os.getenv("OPENSEARCH_INDEX", "siem-events-v1")
        prefix = "siem-events-"
    if (
        not re.fullmatch(prefix + r"[a-z0-9-]{1,60}", index)
        or not url.hostname
        or url.username
        or url.path not in ("", "/")
        or url.query
        or url.fragment
    ):
        raise ImproperlyConfigured("Invalid OpenSearch configuration")
    headers = {"Content-Type": "application/json"}
    if url.scheme == "https":
        context = ssl.create_default_context(cafile=os.getenv("OPENSEARCH_CA"))
        conn = HTTPSConnection(url.hostname, url.port, timeout=5, context=context)
        if os.getenv("OPENSEARCH_USER"):
            auth = (
                os.environ["OPENSEARCH_USER"] + ":" + os.environ["OPENSEARCH_PASSWORD"]
            )
            headers["Authorization"] = (
                "Basic " + base64.b64encode(auth.encode()).decode()
            )
    elif (
        url.scheme == "http"
        and url.hostname in {"127.0.0.1", "::1"}
        and not os.getenv("OPENSEARCH_USER")
    ):
        conn = HTTPConnection(url.hostname, url.port, timeout=5)
    else:
        raise ImproperlyConfigured("Use HTTPS or unauthenticated loopback for fixtures")
    try:
        conn.request(
            method,
            "/" + index + path,
            json.dumps(body).encode() if body is not None else None,
            headers,
        )
        response = conn.getresponse()
        if method == "HEAD" and response.status == 404:
            return False
        if not 200 <= response.status < 300:
            raise Unavailable(f"search HTTP {response.status}")
        if method == "HEAD":
            return True
        return json.loads(response.read(2_000_000))
    except (HTTPException, OSError, ValueError) as exc:
        raise Unavailable("search connection or response error") from exc
    finally:
        conn.close()


def index_document(doc):
    key = doc["agent_id"] + "-" + doc["event_id"]
    result = call("PUT", "/_doc/" + key, doc)
    if result.get("result") not in {"created", "updated"}:
        raise Unavailable("write not confirmed")


def find(workspaces, params):
    filters = [{"terms": {"workspace_id": workspaces}}]
    for key in ("severity", "source", "agent_id"):
        if key in params:
            filters.append({"term": {key: str(params[key])}})
    bounds = {
        op: params[key].isoformat()
        for key, op in (("since", "gte"), ("until", "lte"))
        if key in params
    }
    if bounds:
        filters.append({"range": {"observed_at_utc": bounds}})
    query = {"filter": filters}
    if "q" in params:
        query["must"] = [
            {"match": {"message": {"query": params["q"], "operator": "and"}}}
        ]
    result = call(
        "POST",
        "/_search",
        {
            "query": {"bool": query},
            "sort": [
                {"observed_at_utc": "desc"},
                {"agent_id": "asc"},
                {"event_id": "asc"},
            ],
            "from": 25 * (params["page"] - 1),
            "size": 25,
            "track_total_hits": True,
            "timeout": "3s",
        },
    )
    if result.get("timed_out") or result.get("_shards", {}).get("failed"):
        raise Unavailable("partial search")
    try:
        hits = result["hits"]
        docs = [hit["_source"] for hit in hits["hits"]]
        if any(doc["workspace_id"] not in workspaces for doc in docs):
            raise Unavailable("scope mismatch")
        return {"results": docs, "count": hits["total"]["value"]}
    except (KeyError, TypeError) as exc:
        raise Unavailable("invalid search response") from exc
