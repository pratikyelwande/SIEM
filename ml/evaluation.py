import resource
import time

import numpy as np
from sklearn.metrics import (
    auc,
    average_precision_score,
    confusion_matrix,
    precision_recall_curve,
    precision_recall_fscore_support,
)

from .artifacts import predict, restore, save_model
from .common import write_json


def choose_threshold(y, scores):
    """Maximize validation macro F1 with ties favoring the highest cutoff."""
    if len(np.unique(y)) != 2 or not np.isfinite(scores).all():
        raise ValueError("Validation needs both classes and finite scores")
    order = np.argsort(-scores)
    ordered = scores[order]
    end = np.flatnonzero(np.r_[ordered[1:] != ordered[:-1], True])
    tp = np.r_[0, np.cumsum(y[order])[end]]
    fp = np.r_[0, end + 1] - tp
    fn = y.sum() - tp
    tn = len(y) - y.sum() - fp
    macro = tp / (2 * tp + fp + fn) + tn / (2 * tn + fp + fn)
    candidates = np.r_[np.nextafter(float(ordered[0]), np.inf), ordered[end]]
    return float(candidates[np.argmax(macro)])


def metrics(y, scores, threshold, delays=None, ends=None):
    predictions = (scores.astype(float) >= threshold).astype(int)
    p, r, f, support = precision_recall_fscore_support(
        y, predictions, labels=[0, 1], zero_division=0
    )
    precision, recall, _ = precision_recall_curve(y, scores)
    tn, fp, fn, tp = confusion_matrix(y, predictions, labels=[0, 1]).ravel().tolist()
    report = {
        "classes": [
            {
                "precision": float(p[i]),
                "recall": float(r[i]),
                "f1": float(f[i]),
                "support": int(support[i]),
            }
            for i in (0, 1)
        ],
        "macro_f1": float(f.mean()),
        "pr_auc": float(auc(recall, precision)),
        "average_precision": float(average_precision_score(y, scores)),
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "tp": tp,
        "false_positive_rate": fp / (tn + fp),
        "false_alerts_per_host_day": None,
    }
    if delays is not None:
        detected = delays[(predictions == 1) & (y == 1)]
        report["median_window_delay_s"] = (
            float(np.median(detected)) if len(detected) else None
        )
        report["fp_per_sampled_window_end_day"] = fp / len(np.unique(ends // 86400))
    return report


def evaluate(name, model, data, features, split, config, out, task, train_time):
    key = "flow_y" if task == "flow" else "log_y"
    val = data["validation_" + task]
    target = data["validation_" + key]
    scores = predict(name, model, val)
    threshold = 0.5 if name == "majority" else choose_threshold(target, scores)
    stamp = save_model(out, name, model, threshold, features, split, config)
    meta, loaded = restore(out / name, stamp)
    np.testing.assert_allclose(predict(name, loaded, val), scores, rtol=1e-6, atol=1e-7)
    test = data["test_" + task]
    timing = []
    for i in range(config["latency_trials"] + 5):
        sample = test[[i % len(test)]]
        started = time.perf_counter_ns()
        predict(name, loaded, sample)
        if i >= 5:
            timing.append((time.perf_counter_ns() - started) / 1e6)
    held = predict(name, loaded, test)
    delay = (
        {}
        if task == "flow"
        else {"delays": data["test_delay"], "ends": data["test_ends"]}
    )
    report = {
        "name": name,
        "version": stamp,
        "score_type": meta["score_type"],
        "threshold": threshold,
        "validation": metrics(target, scores, threshold),
        "test": metrics(data["test_" + key], held, threshold, **delay),
        "resources": {
            "fit_seconds": train_time,
            "p95_ms": float(np.percentile(timing, 95)),
            "peak_process_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            / 1024,
        },
        "reload_verified": True,
    }
    if task == "sequence":
        report["test"]["mean_next_event_nll"] = float(held.mean())
    write_json(out / name / "metrics.json", report)
    print(f"{name} held-out macro F1 {report['test']['macro_f1']:.4f}", flush=True)
    return report
