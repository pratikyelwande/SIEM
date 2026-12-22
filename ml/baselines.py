"""Train all classical references before any neural training."""

import argparse
import json
import time
from pathlib import Path

import numpy as np
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from threadpoolctl import threadpool_limits

from .artifacts import BASELINES
from .common import BASE, write_json
from .data import load
from .evaluation import evaluate


def fit(name, data, features, config):
    seed = config["seed"]
    if name == "majority":
        return {"prediction": int(data["train_flow_y"].mean() > 0.5)}
    if name in {"logistic", "forest"}:
        cls = LogisticRegression if name == "logistic" else RandomForestClassifier
        return cls(random_state=seed, **config[name]).fit(
            data["train_flow"], data["train_flow_y"]
        )
    normal = data["train_log_y"] == 0
    if name == "isolation":
        return IsolationForest(random_state=seed, **config[name]).fit(
            data["train_counts"][normal]
        )
    x = data["train_sequence"][normal]
    size = len(features["vocabulary"])
    if name == "frequency":
        counts = np.bincount(x[:, 1:].ravel(), minlength=size)
    elif name == "bigram":
        counts = np.zeros((size, size), dtype=int)
        np.add.at(counts, (x[:, :-1], x[:, 1:]), 1)
    else:
        raise ValueError("Unknown baseline")
    smooth = counts + config["bigram_alpha"]
    return {"cost": (-np.log(smooth / smooth.sum(axis=-1, keepdims=True))).tolist()}


def train(dataset, out, config):
    data, features, split = load(dataset)
    out.mkdir(parents=True, exist_ok=False)
    results = {}
    with threadpool_limits(1):
        for name, (task, _) in BASELINES.items():
            start = time.perf_counter()
            model = fit(name, data, features, config)
            results[name] = evaluate(
                name,
                model,
                data,
                features,
                split,
                config,
                out,
                task,
                time.perf_counter() - start,
            )
    write_json(
        out / "results.json", {"split": split, "config": config, "models": results}
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=Path(".local/split-v1"))
    parser.add_argument("--out", type=Path, default=Path(".local/classical-v1"))
    parser.add_argument("--config", type=Path, default=BASE / "configs/baselines.json")
    args = parser.parse_args()
    train(args.dataset, args.out, json.loads(args.config.read_text()))
