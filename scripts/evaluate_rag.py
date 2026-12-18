"""Offline Phase 7 evaluation. Run with both Python environments' dependencies."""

import argparse
import json
import os
import resource
import statistics
import sys
import time
from pathlib import Path

import django

# Each question has exactly one reviewed relevant section.
CASES = [
    ("Why are SSH logins repeatedly failing?", "RUNBOOK-SSH", 1),
    ("Can a client retry an expired credential?", "RUNBOOK-SSH", 1),
    (
        "Several sign-in attempts appeared at once after reading old logs.",
        "RUNBOOK-SSH",
        2,
    ),
    ("How does a backlog affect timestamps?", "RUNBOOK-SSH", 2),
    ("What is ATT&CK T1110?", "ATT&CK-T1110", 1),
    ("Does guessing prove a compromise?", "ATT&CK-T1110", 1),
    ("How does the Transformer score a BGL sequence?", "RUNBOOK-BGL", 1),
    ("What does a high prediction error mean?", "RUNBOOK-BGL", 1),
    ("How do unknown tokens affect model coverage?", "RUNBOOK-BGL", 2),
    ("What about templates the training vocabulary has never seen?", "RUNBOOK-BGL", 2),
    ("What inventory is needed for CVE-2024-6387?", "CVE-2024-6387", 1),
    (
        "Which installed package versions and vendor patches need verification?",
        "CVE-2024-6387",
        1,
    ),
    ("Which product is listed in KEV for CVE-2024-3400?", "KEV-CVE-2024-3400", 1),
    ("Does the CISA listing establish GlobalProtect exposure?", "KEV-CVE-2024-3400", 1),
]


def metrics(positions):
    return {
        "recall_at_1": sum(p == 1 for p in positions) / len(positions),
        "recall_at_3": sum(0 < p <= 3 for p in positions) / len(positions),
        "mrr": statistics.mean(1 / p if p else 0 for p in positions),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace-id", type=int, required=True)
    parser.add_argument("--generation", action="store_true")
    args = parser.parse_args()
    if os.getenv("SIEM_DISPOSABLE_TEST") != "yes":
        raise SystemExit("Use an isolated fixture database and index.")
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "services/django"))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    django.setup()
    from types import SimpleNamespace

    from detection.scoring import internal
    from knowledge.library import candidates, catalog
    from knowledge.models import Collection

    from services.ai.investigation import generate
    from services.ai.retrieval import ENCODER, RETRIEVER, rank

    snapshot = Collection.objects.get(workspace_id=args.workspace_id)
    labels = {(v["source"], v["section"]): k for k, v in catalog().items()}
    elapsed = []
    keyword = []
    hybrid = []
    for question, source, section in CASES:
        start = time.perf_counter()
        rows = candidates(snapshot, question)
        vector = internal("embed", {"texts": [question]})["vectors"][0]
        lex, fused, _ = rank(vector, [SimpleNamespace(**row) for row in rows])
        elapsed.append((time.perf_counter() - start) * 1000)
        correct = labels[source, section]
        keyword.append(lex.index(correct) + 1 if correct in lex else 0)
        hybrid.append(fused.index(correct) + 1)
    result = dict(
        encoder=ENCODER,
        retriever=RETRIEVER,
        questions=len(CASES),
        sections=len(snapshot.pins),
        bm25=metrics(keyword),
        hybrid=metrics(hybrid),
        bm25_ranks=keyword,
        hybrid_ranks=hybrid,
        retrieval_p95_ms=round(
            statistics.quantiles(elapsed, n=100, method="inclusive")[94], 1
        ),
    )
    if args.generation:
        # Paired context ablation. Same model, choices and question. The deployed
        # guard would normally abstain before asking a model without evidence.
        outcomes = []
        for source, question, event in [
            ("RUNBOOK-SSH", CASES[0][0], "Three failed sign-ins in five minutes."),
            (
                "RUNBOOK-BGL",
                CASES[6][0],
                "Eight BGL events exceeded the surprise threshold.",
            ),
        ]:
            text = catalog()[labels[source, 1]]["text"]
            for supplied in (False, True):
                start = time.perf_counter()
                context = {"question": question}
                if supplied:
                    context.update(E1=event, K1=text)
                model, reply = generate(
                    context, {"support": ["insufficient", "supported by E1 and K1"]}
                )
                outcomes.append(
                    dict(
                        source=source,
                        context=supplied,
                        decision=reply["support"],
                        seconds=round(time.perf_counter() - start, 2),
                    )
                )
        result.update(model=model, paired_ablation=outcomes)
    result.update(
        evaluator_peak_mib=round(
            resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1
        )
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
