"""One CPU candidate per process. The only input is a validated, redacted JSON snapshot."""

import json
import math
import resource
import sys
import time
from functools import partial

import numpy as np
import sklearn
import torch
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from torch import nn

from .networks import costs
from .triage import (
    FEATURES,
    LOCAL_SPLIT,
    MAX_FILE,
    POLICY,
    PROBE,
    decision,
    digest,
    encode,
    require,
    validate,
)
from .triage_model import infer, network, restore, transform

OBJECTIVE = {
    "logistic": "log loss",
    "mlp": "cross entropy",
    "autoencoder": "reconstruction MSE",
    "lstm": "next-event NLL",
    "transformer": "causal next-event NLL",
}


def fit(train, meta):
    family = meta["family"]
    if family == "autoencoder":
        train = [r for r in train if r["normal"] and not r["y"]]
        require(len(train) >= POLICY["min_normal"])
    raw = np.asarray([r["sample"]["x"] for r in train], dtype=float)
    meta.update(center=raw.mean(0).tolist(), scale=np.maximum(raw.std(0), 1).tolist())
    x = transform(meta, [r["sample"] for r in train])
    y = torch.tensor([r["y"] for r in train])
    model = network(family)
    history = []
    if family == "logistic":
        clf = LogisticRegression(random_state=POLICY["seed"], max_iter=200).fit(
            x.numpy(), y.numpy()
        )
        require(clf.n_iter_[0] < 200)
        with torch.no_grad():
            model.weight.copy_(torch.from_numpy(clf.coef_))
            model.bias.copy_(torch.from_numpy(clf.intercept_))
            history.append(
                nn.functional.binary_cross_entropy_with_logits(
                    model(x).flatten(), y.float()
                ).item()
            )
    else:
        optimizer = torch.optim.Adam(model.parameters(), lr=0.025)
        for _ in range(POLICY["epochs"]):
            total = 0
            for i in range(0, len(train), 64):
                xb = x[i : i + 64]
                optimizer.zero_grad()
                if family == "mlp":
                    loss = nn.functional.cross_entropy(model(xb), y[i : i + 64])
                else:
                    loss = costs(family, model, xb).mean()
                loss.backward()
                nn.utils.clip_grad_norm_(
                    model.parameters(), 1.0, error_if_nonfinite=True
                )
                optimizer.step()
                total += loss.item() * len(xb)
            history.append(total / len(train))
    require(all(math.isfinite(loss) for loss in history))
    model.eval()
    meta.update(weights={k: v.tolist() for k, v in model.state_dict().items()})
    return partial(infer, meta, model), history, len(train)


def ratio(a, b):
    return a / b if b else 0.0


def metrics(labels, pred):
    tp = sum(a == b == 1 for a, b in zip(labels, pred, strict=True))
    tn = sum(a == b == 0 for a, b in zip(labels, pred, strict=True))
    fp = labels.count(0) - tn
    fn = labels.count(1) - tp

    def stats(hit, wrong, miss):
        return dict(
            precision=ratio(hit, hit + wrong),
            recall=ratio(hit, hit + miss),
            f1=ratio(2 * hit, 2 * hit + wrong + miss),
            support=hit + miss,
        )

    pos, neg = stats(tp, fp, fn), stats(tn, fn, fp)
    return dict(
        macro_f1=(pos["f1"] + neg["f1"]) / 2,
        recall=pos["recall"],
        fpr=ratio(fp, fp + tn),
        false_alerts=fp,
        confirmed=pos,
        false_positive=neg,
        n=len(labels),
    )


def cutoff(rows, score):
    values = [score(r["sample"]) for r in rows]
    labels = [r["y"] for r in rows]
    options = sorted(set(values))
    cuts = [(a + b) / 2 for a, b in zip(options, options[1:], strict=False)] or options
    return max(
        cuts,
        key=lambda t: (metrics(labels, [int(v >= t) for v in values])["macro_f1"], t),
    )


def evaluate(parts, score, threshold):
    result = {}
    for name in ("holdout", "fresh"):
        values, labels, durations, spans, hosts = [], [], [], [], {}
        cpu_start = time.process_time()
        for r in parts[name]:
            start = time.perf_counter()
            value = score(r["sample"])
            durations.append(1000 * (time.perf_counter() - start))
            labels.append(r["y"])
            values.append(value)
            if r["y"] == 1 and value >= threshold and len(r["sample"]) >= 3:
                spans.append(float(r["sample"][2]))
            hosts.setdefault(r["host"], []).append(
                (r["y"], int(value >= threshold), r["at"] // 86400)
            )
        eval_cpu_ms = (time.process_time() - cpu_start) * 1000.0
        detail = {}
        for i, host in enumerate(sorted(hosts)):
            y, p, d = zip(*hosts[host], strict=True)
            m = metrics(list(y), p)
            detail[str(i + 1)] = dict(
                n=m["n"],
                macro_f1=m["macro_f1"],
                false_per_observed_day=m["false_alerts"] / len(set(d)),
            )
        m = metrics(labels, [int(v >= threshold) for v in values])
        # The review population consists entirely of incidents already raised by rules.
        rules = metrics(labels, [1] * len(labels))
        result[name] = dict(
            **m,
            rule_f1=rules["macro_f1"],
            rule_false_alerts=rules["false_alerts"],
            predicted_alerts=sum(v >= threshold for v in values),
            detection_delay_seconds=float(np.median(spans)) if spans else None,
            eval_cpu_ms=float(eval_cpu_ms),
            max_rss_kib=int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),
            hosts=detail,
            average_precision=float(average_precision_score(labels, values)),
            p95_ms=float(np.percentile(durations, 95)),
            majority_f1=metrics(
                labels,
                [int(sum(row["y"] for row in parts["train"]) * 2 > len(parts["train"]))]
                * len(labels),
            )["macro_f1"],
        )
    return result


def train(snapshot, champion=None):
    start = time.perf_counter()
    cpu = time.process_time()
    torch.set_num_threads(1)
    torch.manual_seed(POLICY["seed"])
    torch.use_deterministic_algorithms(True)
    manifest = snapshot["manifest"]
    parts = snapshot["parts"]
    require(
        manifest["features"] == FEATURES
        and manifest["config"] == POLICY
        and set(parts) == {"train", "tune", "holdout", "fresh"}
    )
    rows = sorted((r for group in parts.values() for r in group), key=lambda r: r["at"])
    validate(rows)
    require(max(r["at"] for r in parts["train"]) < min(r["at"] for r in parts["tune"]))
    require(
        max(r["at"] for k, group in parts.items() if k != "fresh" for r in group)
        < min(r["at"] for r in parts["fresh"])
    )
    if manifest["source"] == "local":
        fit_rows = parts["train"] + parts["tune"]
        test_rows = parts["holdout"] + parts["fresh"]
        require(manifest["split"] == LOCAL_SPLIT)
        require(max(r["at"] for r in fit_rows) < min(r["at"] for r in test_rows))
        require({r["host"] for r in fit_rows}.isdisjoint(r["host"] for r in test_rows))
    for k, group in parts.items():
        require(manifest["splits"][k]["digest"] == digest(group))
    workspace, family, source = (manifest[k] for k in ("workspace", "family", "source"))
    meta = dict(
        workspace=workspace,
        family=family,
        source=source,
        features=FEATURES,
        snapshot=digest(snapshot),
    )
    score, loss, n = fit(parts["train"], meta)
    meta["threshold"] = cutoff(parts["tune"], score)
    reloaded = restore(meta, workspace, family, source)
    probe = score(PROBE)
    require(probe == reloaded(PROBE))
    candidate = evaluate(parts, reloaded, meta["threshold"])
    baseline = None
    if champion:
        previous = restore(champion, workspace, family, source)
        baseline = evaluate(parts, previous, champion["threshold"])
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    card = dict(
        family=family,
        features=FEATURES,
        source=source,
        objective=OBJECTIVE[family],
        torch=str(torch.__version__),
        sklearn=sklearn.__version__,
        loss=loss,
        fit_rows=n,
        threshold=meta["threshold"],
        probe=probe,
        peak_mb=rss,
        cpu_seconds=time.process_time() - cpu,
        seconds=time.perf_counter() - start,
        seed=POLICY["seed"],
    )
    return dict(
        artifact=meta,
        card=card,
        candidate=candidate,
        champion=baseline,
        reasons=decision(candidate, baseline, rss),
    )


if __name__ == "__main__":
    resource.setrlimit(resource.RLIMIT_CPU, (POLICY["seconds"], POLICY["seconds"] + 1))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    data = sys.stdin.buffer.read(2 * MAX_FILE + 1)
    require(len(data) <= 2 * MAX_FILE)
    sys.stdout.buffer.write(encode(train(**json.loads(data))))
