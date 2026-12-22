"""Fixed CPU architectures and feature transforms for both training and private scoring."""

import math
from functools import partial

import torch
from torch import nn

from .networks import CausalEncoder, NextEvent, costs
from .triage import FAMILIES, FEATURES, checked_sample, require

SEQUENCE = ("lstm", "transformer")


def network(family):
    if family == "logistic":
        return nn.Linear(3, 1)
    if family == "mlp":
        return nn.Sequential(nn.Linear(3, 12), nn.ReLU(), nn.Linear(12, 2))
    if family == "autoencoder":
        return nn.Sequential(nn.Linear(3, 2), nn.Tanh(), nn.Linear(2, 3))
    if family == "lstm":
        return NextEvent(9, 8, 12)
    if family == "transformer":
        return CausalEncoder(
            9, dict(hidden=16, capacity=34, layers=1, heads=2, ffn=32, dropout=0.0)
        )
    raise ValueError("Unregistered family")


def transform(meta, samples):
    for sample in samples:
        checked_sample(sample)
    if meta["family"] in SEQUENCE:
        return torch.tensor(
            [s["tokens"] + [0] * (34 - len(s["tokens"])) for s in samples],
            dtype=torch.long,
        )
    values = torch.tensor([s["x"] for s in samples], dtype=torch.float32)
    return (values - torch.tensor(meta["center"])) / torch.tensor(meta["scale"])


@torch.inference_mode()
def infer(meta, model, sample):
    x = transform(meta, [sample])
    family = meta["family"]
    if family == "logistic":
        value = model(x).sigmoid().item()
    elif family == "mlp":
        value = model(x).softmax(1)[0, 1].item()
    else:
        value = costs(family, model, x).item()
    require(math.isfinite(value) and value >= 0)
    return value


def restore(meta, workspace, family, source):
    require(
        meta["features"] == FEATURES
        and meta["family"] == family
        and meta["workspace"] == workspace
        and meta["source"] == source
    )
    require(family in FAMILIES and source in ("synthetic", "local"))
    require(math.isfinite(meta["threshold"]) and meta["threshold"] >= 0)
    require(
        len(meta["center"]) == len(meta["scale"]) == 3
        and all(math.isfinite(x) for x in meta["center"])
        and all(math.isfinite(x) and x > 0 for x in meta["scale"])
    )
    model = network(family)
    tensors = {
        name: torch.tensor(data, dtype=torch.float32)
        for name, data in meta["weights"].items()
    }
    require(all(torch.isfinite(t).all() for t in tensors.values()))
    model.load_state_dict(tensors, strict=True)
    model.eval()
    return partial(infer, meta, model)
