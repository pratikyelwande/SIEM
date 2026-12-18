import json
from uuid import uuid4

import numpy as np
import pytest
import torch
from fastapi.testclient import TestClient

from ml.artifacts import NEURAL, predict, restore, save_model
from ml.common import BASE, FEATURE_VERSION, WINDOW, flow_vector, prepare
from ml.data import fit_features
from ml.deep import fit, require_baselines
from ml.networks import make_model
from services.ai.app import create_app

FLOW = {"duration": 3, "protocol": "tcp", "flag": "SF", "src_bytes": 10, "dst_bytes": 8}


@pytest.fixture
def setup():
    torch.set_num_threads(1)
    cfg = json.loads((BASE / "configs/deep.json").read_text())
    for name in NEURAL:
        cfg[name]["epochs"] = 2
    features = fit_features(
        [(1, flow_vector(**FLOW), "normal")], [(0, ["seen"] * WINDOW, 0, 0, 0)]
    )
    return cfg, features


def test_reject_different_split(tmp_path):
    p = tmp_path / "results.json"
    p.write_text('{"split":"unexpected","models":{}}')
    with pytest.raises(ValueError, match="baselines"):
        require_baselines(p, "different")


def test_lstm_future_does_not_change_prefix(setup):
    cfg, features = setup
    model = make_model("lstm", features, cfg["lstm"]).eval()
    a = torch.ones(1, WINDOW, dtype=torch.long)
    b = a.clone()
    b[:, 5:] = 3
    torch.testing.assert_close(model(a)[:, :5], model(b)[:, :5], rtol=0, atol=0)


@pytest.mark.parametrize("name", list(NEURAL))
def test_reproducible_fit_and_reload(setup, tmp_path, name):
    cfg, features = setup
    rng = np.random.default_rng(17)
    data = {}
    for split in ("train", "validation"):
        data[split + "_flow"] = rng.random((20, 17), dtype=np.float32)
        data[split + "_counts"] = rng.random((20, 4), dtype=np.float32)
        data[split + "_sequence"] = rng.integers(1, 4, (20, 8))
        for y in ["log_y", "flow_y"]:
            data[split + "_" + y] = np.arange(20) % 2
    model, history, selected = fit(name, data, features, cfg)
    assert selected == min(history, key=lambda row: row[2])[0]
    if name != "mlp":
        # Positive examples may not influence a normal-only fit or checkpoint choice.
        for s in ("train", "validation"):
            data[s + "_" + NEURAL[name][0]][1::2] = 0
    assert fit(name, data, features, cfg)[1] == history
    version = save_model(tmp_path, name, model, 0.5, features, "fixture", cfg)
    _, loaded = restore(tmp_path / name, version)
    x = data["validation_" + NEURAL[name][0]]
    np.testing.assert_array_equal(predict(name, model, x), predict(name, loaded, x))


@pytest.fixture
def service(setup, tmp_path, monkeypatch):
    cfg, features = setup
    root = tmp_path / "deep-v1"
    root.mkdir()
    pins = {}
    for name in NEURAL:
        model = make_model(name, features, cfg[name]).eval()
        pins[name] = save_model(root, name, model, 0.5, features, "unit", cfg)
    monkeypatch.setenv("SIEM_INFERENCE_TOKEN", "T" * 48)
    monkeypatch.setenv("SIEM_MODEL_ROOT", str(tmp_path))
    monkeypatch.setenv("SIEM_MODEL_PINS", json.dumps(pins))
    return root, pins, {"Authorization": "Bearer " + "T" * 48}


def payload(name, version):
    sample = {"kind": "flow", "event_id": str(uuid4()), **FLOW}
    if name != "mlp":
        sample = {
            "kind": "window",
            "events": [
                {
                    "event_id": str(uuid4()),
                    "observed_at_utc": f"2025-01-01T01:02:0{i}Z",
                    "kind": "synthetic",
                    "component": "test",
                    "message": "private example",
                }
                for i in range(WINDOW)
            ],
        }
    return {
        "schema_version": "1",
        "feature_version": FEATURE_VERSION,
        "model_id": name,
        "model_version": version,
        "sample": sample,
    }


def test_security_schema_and_failures(service, monkeypatch):
    _, pins, headers = service
    with TestClient(create_app()) as client:
        p = payload("mlp", pins["mlp"])
        assert client.get("/health").status_code == 200
        assert client.get("/ready").status_code == 401
        assert client.post("/v1/score", json=p).status_code == 401
        client.headers.update(headers)
        assert client.get("/ready").json()["models"] == pins
        assert client.post("/v1/score", content=b"x" * 131073).status_code == 413
        for change, code in [
            ({"model_version": "0" * 64}, 409),
            ({"feature_version": "v999"}, 409),
            ({"schema_version": "7"}, 422),
            ({"model_id": "forest"}, 503),
            ({"unexpected": "sensitive"}, 422),
        ]:
            res = client.post("/v1/score", json={**p, **change})
            assert res.status_code == code
            assert "sensitive" not in res.text
        p["sample"]["src_bytes"] = -1
        assert client.post("/v1/score", json=p).status_code == 422
        p = payload("lstm", pins["lstm"])
        p["sample"]["events"].reverse()
        assert client.post("/v1/score", json=p).status_code == 422
        p["sample"]["events"].pop()
        assert client.post("/v1/score", json=p).status_code == 422

        def broken(*args):
            raise ValueError("sensitive")

        monkeypatch.setattr("services.ai.app.predict", broken)
        res = client.post("/v1/score", json=payload("mlp", pins["mlp"]))
        assert res.status_code == 503 and "sensitive" not in res.text
        assert "score" not in res.json()


def test_scoring_matches_offline(service):
    root, pins, headers = service
    with TestClient(create_app(), headers=headers) as client:
        for name, version in pins.items():
            p = payload(name, version)
            res = client.post("/v1/score", json=p)
            assert res.status_code == 200, res.text
            assert "private example" not in res.text
            result = res.json()
            assert result["unknown_tokens"] == (0 if name == "mlp" else WINDOW)
            assert result["model_version"] == version
            meta, model = restore(root / name, version)
            x = prepare(
                [FLOW] if name == "mlp" else [["unseen"] * WINDOW],
                meta["features"],
                meta["task"],
            )
            assert result["score"] == pytest.approx(float(predict(name, model, x)[0]))
            assert result["exceeds_threshold"] == (
                result["score"] >= result["threshold"]
            )


def test_unavailable_model_no_substitution(service):
    root, pins, headers = service
    (root / "mlp" / "weights").write_bytes(b"corrupt")
    with TestClient(create_app(), headers=headers) as client:
        assert client.get("/ready").status_code == 503
        res = client.post("/v1/score", json=payload("mlp", pins["mlp"]))
        assert res.status_code == 503 and "score" not in res.json()


def test_no_key_or_models(monkeypatch):
    monkeypatch.delenv("SIEM_INFERENCE_TOKEN", raising=False)
    with (
        pytest.raises(RuntimeError, match="SIEM_INFERENCE_TOKEN"),
        TestClient(create_app()),
    ):
        pass
    monkeypatch.setenv("SIEM_INFERENCE_TOKEN", "Z" * 40)
    monkeypatch.setenv("SIEM_MODEL_PINS", "{}")
    with TestClient(
        create_app(), headers={"Authorization": "Bearer " + "Z" * 40}
    ) as client:
        assert client.get("/ready").status_code == 503


def test_same_width_wrong_feature_order_is_rejected(service):
    from ml.common import digest

    root, _, _ = service
    path = root / "mlp" / "manifest.json"
    manifest = json.loads(path.read_text())
    manifest["features"]["protocols"].reverse()
    path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="Incompatible feature"):
        restore(path.parent, digest(path.read_bytes()))
