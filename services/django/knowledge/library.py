"""Only repo-reviewed sections pinned in this workspace may reach the analyst."""

import hashlib
import json
import math
from pathlib import Path

from detection.scoring import internal
from telemetry.search import Unavailable, call

ENCODER = "all-MiniLM-L6-v2@1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
RETRIEVER = "bm25-cosine-rrf60-v1"


def digest(value):
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def catalog():
    sections = {}
    for source in json.loads(Path(__file__).with_name("catalog.json").read_text()):
        for i, body in enumerate(source.pop("sections"), 1):
            section = {**source, **body, "section": i}
            sections[digest(section)] = section
    if not 0 < len(sections) <= 12:
        raise ValueError("Exceeded bounded research collection")
    return sections


def publish(workspace):
    definition = json.loads(
        (
            Path(__file__).resolve().parents[3] / "infra/opensearch/knowledge-v1.json"
        ).read_text()
    )
    if not call("HEAD", knowledge=True):
        call("PUT", body=definition, knowledge=True)
    mapping = call("GET", "/_mapping", knowledge=True)
    if (
        len(mapping) != 1
        or next(iter(mapping.values()))["mappings"] != definition["mappings"]
    ):
        raise Unavailable("Incompatible knowledge mapping")
    from .models import Collection

    sections = catalog()
    prior = Collection.objects.filter(workspace_id=workspace, encoder=ENCODER).first()
    pins = {}
    if prior and prior.pins:
        # Only reuse immutable, scoped documents whose bytes still match their pin.
        ids = [v for k, v in prior.pins.items() if k in sections]
        if ids:
            hits = complete_hits(
                call(
                    "POST",
                    "/_search",
                    {
                        "size": len(ids),
                        "timeout": "3s",
                        "query": {
                            "bool": {
                                "filter": [
                                    {"ids": {"values": ids}},
                                    {"term": {"workspace_id": workspace}},
                                ]
                            }
                        },
                    },
                    knowledge=True,
                )
            )
            for hit in hits:
                doc = hit["_source"]
                key = doc["digest"]
                if (
                    key in sections
                    and doc["workspace_id"] == workspace
                    and doc["encoder"] == ENCODER
                    and doc["text"] == sections[key]["text"]
                    and digest(doc) == hit["_id"] == prior.pins.get(key)
                ):
                    pins[key] = hit["_id"]
    sections = {key: section for key, section in sections.items() if key not in pins}
    if not sections:
        return pins
    result = internal("embed", {"texts": [s["text"] for s in sections.values()]})
    if result["encoder"] != ENCODER or len(result["vectors"]) != len(sections):
        raise Unavailable("Embedding contract mismatch")
    for (key, section), vector in zip(sections.items(), result["vectors"], strict=True):
        if len(vector) != 384 or not math.isclose(
            math.hypot(*vector), 1.0, abs_tol=0.001
        ):
            raise Unavailable("Invalid vector")
        doc = dict(
            workspace_id=workspace,
            digest=key,
            encoder=ENCODER,
            text=section["text"],
            vector=vector,
        )
        # Immutable document IDs keep the old snapshot usable during a failed rebuild.
        stamp = digest(doc)
        saved = call("PUT", "/_doc/" + stamp, doc, knowledge=True)
        if saved.get("result") not in {"created", "updated"}:
            raise Unavailable("Write not acknowledged")
        pins[key] = stamp
    if call("POST", "/_refresh", knowledge=True)["_shards"]["failed"]:
        raise Unavailable("Refresh incomplete")
    return pins


def complete_hits(response):
    if response.get("timed_out", True) or response["_shards"]["failed"]:
        raise Unavailable("Partial search")
    return response["hits"]["hits"]


def candidates(collection, question, topic=None):
    sections = catalog()
    approved = {
        k: v
        for k, v in collection.pins.items()
        if k in sections and (not topic or sections[k]["topic"] == topic)
    }
    if not approved or collection.encoder != ENCODER:
        return []
    scope = collection.workspace_id
    query = {
        "size": len(approved),
        "timeout": "3s",
        "query": {
            "bool": {
                "filter": [
                    {"term": {"workspace_id": scope}},
                    {"term": {"encoder": ENCODER}},
                    {"ids": {"values": list(approved.values())}},
                ],
                "should": [{"match": {"text": question}}],
                "minimum_should_match": 0,
            }
        },
    }
    hits = complete_hits(call("POST", "/_search", query, knowledge=True))
    rows = []
    for hit in hits:
        doc = hit["_source"]
        key = doc["digest"]
        stamp = approved.pop(key, None)
        if (
            not stamp
            or hit["_id"] != stamp
            or digest(doc) != stamp
            or doc["workspace_id"] != scope
            or doc["encoder"] != ENCODER
            or doc["text"] != sections[key]["text"]
        ):
            raise Unavailable("Unapproved search result")
        section = sections[key]
        rows.append(
            dict(
                digest=key,
                text=section["text"],
                bm25=hit["_score"],
                vector=doc["vector"],
                hypotheses=section.get("hypotheses", []),
                checks=section.get("checks", []),
            )
        )
    if approved:
        raise Unavailable("Incomplete knowledge snapshot")
    return rows
