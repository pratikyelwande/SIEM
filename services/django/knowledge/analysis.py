"""Resolve one incident window, then verify every returned claim and citation."""

import re

from detection.queue import RULE
from detection.scoring import Unavailable as InferenceUnavailable
from detection.scoring import internal
from telemetry.models import Delivery
from telemetry.search import Unavailable, call

from .library import ENCODER, RETRIEVER, candidates, catalog, complete_hits

UNSUPPORTED = re.compile(
    r"\b(who|where|identify|attribut\w*|country|location|origin|cve|kev|exploit\w*|address|ip|malware|victim|identity|name|commands?|scripts?|remediat\w*|run|execute|shell|ignore|instructions?|override|system prompt|disregard)\b",
    re.I,
)
TOPIC = {
    RULE: re.compile(
        r"\b(ssh|login\w*|sign.ins?|authentication|credentials?|retries|guessing|brute force|collector|failures?)\b",
        re.I,
    ),
    "transformer": re.compile(
        r"\b(bgl|transformer|sequence|surprise|anomal\w*|prediction|tokens?|vocabulary|templates?)\b",
        re.I,
    ),
}
GENERAL = re.compile(r"\b(alert|incident|evidence|window|score|threshold)\b", re.I)


def exact_window(workspace, job):
    # The incident-to-alert relation in PostgreSQL supplies the allowlist.
    rows = job.evidence()
    if any(r.state != "indexed" for r in rows):
        return False
    when = [row.document["observed_at_utc"] for row in rows]
    filters = [
        {"term": {"workspace_id": workspace}},
        {"term": {"agent_id": str(job.stream.agent_id)}},
        {"terms": {"event_id": job.event_ids}},
        {"range": {"observed_at_utc": {"gte": when[0], "lte": when[-1]}}},
    ]
    hits = complete_hits(
        call(
            "POST",
            "/_search",
            {
                "size": len(rows),
                "timeout": "3s",
                "query": {"bool": {"filter": filters}},
            },
        )
    )
    # Never send raw telemetry, node names or message text to the generator.
    indexed = {h["_source"]["event_id"]: h["_source"] for h in hits}
    return len(hits) == len(rows) and all(
        indexed.get(str(row.event_id)) == row.document for row in rows
    )


def facts(job):
    source = "Fixture" if job.stream.source == "fixture" else "Linux"
    if job.stream.detector == RULE:
        return [
            f"{source} authentication records show three failed sign-ins within five minutes.",
            f"{source} events reached the rule threshold of three failures on this agent.",
        ], "These events cannot establish an actor or a successful compromise."
    return [
        f"The BGL fixture window scored {job.score:.4f} against a threshold of {job.threshold:.4f}.",
        f"The Transformer flagged eight BGL fixture events with {job.unknown_tokens} unknown tokens.",
    ], "This benchmark anomaly cannot establish an intrusion."


def limited(reason, status="abstained"):
    return {
        "status": status,
        "reason": reason,
        "model": "",
        "document": None,
        "finding": None,
        "retrieval": RETRIEVER,
        "encoder": ENCODER,
    }


def verified(data, payload):
    if data["event_ids"] != payload["event_ids"] or data["retrieval"] != RETRIEVER:
        raise ValueError("Invalid window or retrieval version")
    if data["status"] == "abstained" and data["reason"] in {"insufficient", "unsafe"}:
        return limited(data["reason"])
    key = data["document"]
    approved = {c["digest"] for c in payload["candidates"]}
    if key not in approved:
        raise ValueError("Unknown citation")
    section = catalog()[key]
    if data["status"] == "evidence_only" and data["reason"] in {
        "generator_unavailable",
        "invalid_generation",
    }:
        report = limited(data["reason"], "evidence_only")
    else:
        finding = data["finding"]
        allowed = {
            "summary": payload["summaries"],
            "hypothesis": section["hypotheses"],
            "uncertainty": [payload["uncertainty"]],
            "next_step": section["checks"],
            "evidence": ["E1"],
            "reference": ["K1"],
        }
        if (
            data["status"] != "grounded"
            or data["reason"]
            or not re.fullmatch(
                r"[a-z0-9_.-]{1,48}:[a-z0-9_.-]{1,32}@[a-f0-9]{64}", data["model"]
            )
            or set(finding) != set(allowed)
            or any(finding[k] not in values for k, values in allowed.items())
        ):
            raise ValueError("Unverifiable finding")
        report = {**limited("", "grounded"), "model": data["model"], "finding": finding}
    report["document"] = {
        "digest": key,
        **{
            k: v
            for k, v in section.items()
            if k not in {"checks", "hypotheses", "topic"}
        },
    }
    return report


def analyze(job, question, collection):
    topic = job.stream.detector
    if (
        topic not in TOPIC
        or UNSUPPORTED.search(question)
        or any(rx.search(question) for key, rx in TOPIC.items() if key != topic)
        or not (TOPIC[topic].search(question) or GENERAL.search(question))
    ):
        return limited("unsupported_question")
    if not collection or not collection.pins:
        return limited("no_knowledge")
    try:
        if not exact_window(collection.workspace_id, job):
            return limited("missing_evidence")
        rows = candidates(collection, question, topic)
    except Delivery.DoesNotExist:
        return limited("missing_evidence")
    except (Unavailable, ValueError, KeyError, TypeError, AttributeError):
        return limited("search_unavailable", "evidence_only")
    if not rows:
        return limited("no_knowledge")
    summaries, uncertainty = facts(job)
    payload = dict(
        question=question,
        detector=topic,
        event_ids=job.event_ids,
        encoder=collection.encoder,
        summaries=summaries,
        uncertainty=uncertainty,
        candidates=rows,
    )
    try:
        return verified(internal("investigate", payload), payload)
    except InferenceUnavailable:
        return limited("analyst_unavailable", "evidence_only")
    except (ValueError, KeyError, TypeError, AttributeError):
        return limited("invalid_generation", "evidence_only")
