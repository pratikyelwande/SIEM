"""Offline fitting with frozen baselines, deterministic CPU execution and validation selection."""

import argparse
import copy
import csv
import json
import math
import time
from pathlib import Path

import torch
from torch.nn import functional as F

from .artifacts import BASELINES, NEURAL
from .common import BASE, write_json
from .data import load
from .evaluation import evaluate
from .networks import costs, make_model


def require_baselines(path, split):
    result = json.loads(path.read_text())
    if (
        result["split"] != split
        or set(result["models"]) != set(BASELINES)
        or not all(entry["reload_verified"] for entry in result["models"].values())
    ):
        raise ValueError("Run and verify all baselines on this split first")
    return result["models"]


def fit(name, data, features, settings):
    torch.manual_seed(settings["seed"])
    cfg = settings[name]
    task = NEURAL[name][0]
    model = make_model(name, features, cfg)
    optimizer = torch.optim.AdamW(model.parameters(), lr=cfg["lr"])

    def samples(split):
        x = torch.from_numpy(data[split + "_" + task])
        if name == "mlp":
            return x, torch.from_numpy(data[split + "_flow_y"])
        return x[data[split + "_log_y"] == 0], None

    train, labels = samples("train")
    valid, targets = samples("validation")
    if labels is not None:
        weights = len(labels) / (2 * torch.bincount(labels).float())

    def objective(x, y):
        if name == "mlp":
            return F.cross_entropy(model(x), y, weight=weights)
        return costs(name, model, x).mean()

    best = math.inf
    history = []
    for epoch in range(1, cfg["epochs"] + 1):
        model.train()
        for idx in torch.randperm(len(train)).split(cfg["batch"]):
            optimizer.zero_grad(set_to_none=True)
            loss = objective(train[idx], None if labels is None else labels[idx])
            loss.backward()
            torch.nn.utils.clip_grad_norm_(
                model.parameters(), 1.0, error_if_nonfinite=True
            )
            optimizer.step()
        model.eval()
        with torch.no_grad():
            train_loss = objective(train, labels).item()
            valid_loss = objective(valid, targets).item()
        if not math.isfinite(train_loss + valid_loss):
            raise ValueError("Non-finite loss")
        history.append((epoch, train_loss, valid_loss))
        if valid_loss < best:
            best = valid_loss
            selected = epoch
            checkpoint = copy.deepcopy(model.state_dict())
    if not history:
        raise ValueError("Positive epoch budget required")
    model.load_state_dict(checkpoint)
    return model.eval(), history, selected


def train(dataset, baselines, out, config, comparison=None):
    data, features, split = load(dataset)
    refs = require_baselines(baselines / "results.json", split)
    names = ("mlp", "autoencoder", "lstm")
    if comparison is not None:
        prior = json.loads((comparison / "results.json").read_text())
        if prior["split"] != split or not prior["models"]["lstm"]["reload_verified"]:
            raise ValueError("LSTM comparison requires the identical verified split")
        refs = {**refs, "lstm": prior["models"]["lstm"]}
        names = ("transformer",)
    out.mkdir(parents=True, exist_ok=False)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    results = {}
    for name in names:
        task = NEURAL[name][0]
        start = time.perf_counter()
        model, history, selected = fit(name, data, features, config)
        report = evaluate(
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
        with (out / name / "loss.csv").open("w", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(["epoch", "train_loss", "validation_loss"])
            writer.writerows(history)
        report["selected_epoch"] = selected
        report["selected_validation_loss"] = history[selected - 1][2]
        report["baseline_macro_f1"] = {
            ref: refs[ref]["test"]["macro_f1"]
            for ref in refs
            if (BASELINES | NEURAL)[ref][0] == task
        }
        if name == "transformer":
            report["baseline_mean_next_event_nll"] = {
                k: refs[k]["test"]["mean_next_event_nll"]
                for k in report["baseline_macro_f1"]
            }
        report["parameter_count"] = sum(p.numel() for p in model.parameters())
        write_json(out / name / "metrics.json", report)
        results[name] = report
    write_json(
        out / "results.json", {"split": split, "config": config, "models": results}
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=Path(".local/split-v1"))
    parser.add_argument("--baselines", type=Path, default=Path(".local/classical-v1"))
    parser.add_argument("--out", type=Path)
    parser.add_argument("--transformer", action="store_true")
    parser.add_argument("--comparison", type=Path, default=Path(".local/deep-v1"))
    parser.add_argument("--config", type=Path)
    args = parser.parse_args()
    suite = "transformer" if args.transformer else "deep"
    config = args.config or BASE / "configs" / f"{suite}.json"
    train(
        args.dataset,
        args.baselines,
        args.out or Path(f".local/{suite}-v1"),
        json.loads(config.read_text()),
        args.comparison if args.transformer else None,
    )
