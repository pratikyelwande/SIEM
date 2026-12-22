import gzip
import json
from pathlib import Path

import numpy as np
import pytest
from sklearn.metrics import f1_score

from ml.artifacts import BASELINES, predict, restore
from ml.baselines import train
from ml.common import (
    BASE,
    SPLITS,
    WINDOW,
    canonical,
    digest,
    encode,
    flow_vector,
    prepare,
)
from ml.data import acquire, fit_features, load, partition, read_flows, read_windows
from ml.evaluation import choose_threshold


def test_input_integrity(tmp_path):
    with pytest.raises(ValueError, match="Missing"):
        acquire(tmp_path)
    (tmp_path / "kdd.gz").write_bytes(b"wrong dataset")
    with pytest.raises(ValueError, match="altered"):
        acquire(tmp_path)


def test_grouping_is_label_independent(tmp_path):
    with gzip.open(tmp_path / "flow.gz", "wt") as f:
        for label in ["normal", "back"]:
            f.write(
                ",".join(
                    ["1", "tcp", "http", "SF", "16", "3"] + ["0"] * 35 + [label + "."]
                )
                + "\n"
            )
    splits, summary = read_flows(tmp_path / "flow.gz")
    assert summary == {
        "source_rows": 2,
        "retained": 1,
        "conflicting_binary_signatures": 1,
    }
    assert splits[partition((1, "tcp", "SF", 16, 3))][0][2] == "normal"


def test_disjoint_causal_windows(tmp_path):
    path = tmp_path / "bgl.log"
    path.write_text(
        "".join(f"- {i} date n t n RAS SYS INFO test message\n" for i in range(2000))
    )
    groups = read_windows(path)
    assert [start for s in SPLITS for start, *_ in groups[s]] == list(
        range(0, 2000, WINDOW)
    )
    assert groups["train"][-1][-1] < groups["validation"][0][-1] < groups["test"][0][-1]
    path.write_text(path.read_text().replace("- 0 ", "- 5 ", 1))
    with pytest.raises(ValueError, match="order"):
        read_windows(path)


def test_train_only_and_unknowns():
    flow = {
        "duration": 0,
        "protocol": "udp",
        "flag": "SF",
        "src_bytes": 1,
        "dst_bytes": 5,
    }
    features = fit_features(
        [(1, flow_vector(**flow), "normal")], [(0, ["seen"] * WINDOW, 0, 0, 0)]
    )
    assert encode([["held"] * WINDOW], features).tolist() == [[1] * WINDOW]
    assert "held" not in features["vocabulary"]
    assert prepare([flow], features, "flow")[0, :3].tolist() == [0, 0, 0]
    assert prepare([["seen"] * WINDOW], features, "counts").sum() == 1
    with pytest.raises(ValueError):
        prepare([["seen"]], features, "sequence")


def test_validation_threshold_including_ties():
    y = np.array([0, 1, 1, 0, 0])
    scores = np.array([0.3, 0.3, 0.2, 0.1, 0.05])
    best = choose_threshold(y, scores)
    expected = max(f1_score(y, scores >= t, average="macro") for t in [*scores, 1.0])
    assert f1_score(y, scores >= best, average="macro") == pytest.approx(expected)
    with pytest.raises(ValueError):
        choose_threshold(np.ones(5), scores)


def test_all_baselines_and_reload(tmp_path, monkeypatch):
    flow = flow_vector(1, "tcp", "SF", 2, 5)
    features = fit_features([(0, flow, "normal")], [(0, ["seen"] * WINDOW, 0, 0, 0)])
    rng = np.random.default_rng(2)
    data = {}
    for name in SPLITS:
        data[name + "_flow"] = rng.normal(size=(16, len(flow))).astype(np.float32)
        data[name + "_counts"] = rng.random((16, 4))
        data[name + "_sequence"] = rng.integers(1, 4, size=(16, WINDOW))
        for y in ("flow_y", "log_y"):
            data[name + "_" + y] = np.arange(16) % 2
    data["test_delay"] = data["test_ends"] = np.arange(16)
    cfg = json.loads((BASE / "configs/baselines.json").read_text())
    cfg["latency_trials"] = 3
    cfg["forest"]["n_estimators"] = cfg["isolation"]["n_estimators"] = 3
    cfg["isolation"]["max_samples"] = 8
    monkeypatch.setattr("ml.baselines.load", lambda _: (data, features, "test-split"))
    out = tmp_path / "models"
    train(None, out, cfg)
    results = json.loads((out / "results.json").read_text())["models"]
    assert results.keys() == BASELINES.keys()
    for name, report in results.items():
        directory = out / name
        version = report["version"]
        meta, model = restore(directory, version)
        assert np.isfinite(predict(name, model, data["test_" + meta["task"]])).all()
        with pytest.raises(ValueError, match="Unapproved"):
            restore(directory, "untrusted")
        (directory / "weights").write_bytes(b"damaged")
        with pytest.raises(ValueError, match="checksum"):
            restore(directory, version)


@pytest.mark.skipif(
    not Path(".local/split-v1").is_dir(), reason="Optional local benchmark data absent"
)
def test_actual_split_and_feature_hashes():
    data, features, key = load(Path(".local/split-v1"))
    assert key == digest(
        canonical(json.loads(Path(".local/split-v1/split.json").read_text()))
    )
    assert np.allclose(
        data["train_flow"][:, :3].astype(float).mean(axis=0), 0, atol=1e-6
    )
    assert len(set(data["train_sequence"].ravel())) == len(features["vocabulary"]) - 3
    used = set()
    for split in SPLITS:
        rows = {x.tobytes() for x in data[split + "_flow"]}
        assert not rows & used
        used.update(rows)
    assert np.array_equal(
        np.concatenate([data[s + "_log_ids"] for s in SPLITS]), np.arange(0, 2000, 8)
    )
