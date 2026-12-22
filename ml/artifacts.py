"""Only load bytes named by an independently approved manifest digest."""

import json
import math
from pathlib import Path

import numpy as np

from .common import canonical, digest, validate_features, write_json

BASELINES = {
    "majority": ("flow", "majority_class"),
    "logistic": ("flow", "class_1_probability"),
    "forest": ("flow", "class_1_probability"),
    "frequency": ("sequence", "mean_unigram_nll"),
    "bigram": ("sequence", "mean_next_event_nll"),
    "isolation": ("counts", "negative_score_samples"),
}
NEURAL = {
    "transformer": ("sequence", "mean_next_event_nll"),
    "mlp": ("flow", "class_1_probability"),
    "autoencoder": ("counts", "reconstruction_mse"),
    "lstm": ("sequence", "mean_next_event_nll"),
}
MODELS = BASELINES | NEURAL
SKLEARN = {"logistic", "forest", "isolation"}


def suite(name):
    if name == "transformer":
        return "transformer-v1"
    return "deep-v1" if name in NEURAL else "classical-v1"


def save_model(out: Path, name, model, threshold, features, split, config):
    task, score_type = MODELS[name]
    if name in SKLEARN:
        import skops.io as sio

        blob = sio.dumps(model)
    elif name in NEURAL:
        from safetensors.torch import save

        blob = save(model.state_dict())
    else:
        blob = canonical(model)
    metadata = {
        "name": name,
        "task": task,
        "score_type": score_type,
        "threshold": float(threshold),
        "features": features,
        "split": split,
        "weights": digest(blob),
        "config": config,
    }
    directory = out / name
    directory.mkdir()
    (directory / "weights").write_bytes(blob)
    write_json(directory / "manifest.json", metadata)
    return digest((directory / "manifest.json").read_bytes())


def restore(directory, expected):
    path = Path(directory)
    manifest = (path / "manifest.json").read_bytes()
    if digest(manifest) != expected:
        raise ValueError("Unapproved manifest")
    meta = json.loads(manifest)
    name = meta["name"]
    validate_features(meta["features"])
    if not math.isfinite(meta["threshold"]) or MODELS.get(name) != (
        meta["task"],
        meta["score_type"],
    ):
        raise ValueError("Incompatible model manifest")
    weights = (path / "weights").read_bytes()
    if digest(weights) != meta["weights"]:
        raise ValueError("Weight checksum mismatch")
    if name in SKLEARN:
        import skops.io as sio

        model = sio.loads(weights, trusted=[])
    elif name in NEURAL:
        from safetensors.torch import load

        from .networks import make_model

        model = make_model(name, meta["features"], meta["config"][name])
        model.load_state_dict(load(weights), strict=True)
        model.eval()
    else:
        model = json.loads(weights)
    return meta, model


def predict(name, model, x):
    if name in {"logistic", "forest"}:
        result = model.predict_proba(x)[:, 1]
    elif name == "isolation":
        result = -model.score_samples(x)
    elif name == "majority":
        result = np.full(len(x), model["prediction"], dtype=float)
    elif name == "frequency":
        result = np.array(model["cost"])[x[:, 1:]].mean(1)
    elif name == "bigram":
        result = np.array(model["cost"])[x[:, :-1], x[:, 1:]].mean(1)
    elif name in NEURAL:
        from .networks import score

        result = score(name, model, x)
    else:
        raise ValueError("Unknown model")
    if not np.isfinite(result).all():
        raise ValueError("Non-finite scores")
    return result
