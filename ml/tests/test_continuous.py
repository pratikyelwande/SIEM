import copy
import secrets
import sys

import pytest
from fastapi.testclient import TestClient

from ml.continuous import train
from ml.triage import (
    FAMILIES,
    FEATURES,
    POLICY,
    PROBE,
    Skip,
    decision,
    digest,
    drift,
    fixture,
    load,
    partition,
    snapshot,
    store,
)
from ml.triage_model import restore
from services.ai.app import create_app


def data(family="logistic"):
    return snapshot(1, "synthetic", family, partition(fixture(100), family, [], 0))


@pytest.mark.parametrize("family", FAMILIES)
def test_real_candidate_reload(family):
    snap = data(family)
    out = train(snap)
    assert out["card"]["loss"] and out["card"]["peak_mb"] > 0
    assert out["candidate"]["fresh"]["n"] == 20
    assert out["candidate"]["fresh"]["rule_false_alerts"] == 10
    assert 0 <= out["candidate"]["fresh"]["predicted_alerts"] <= 20
    assert out["candidate"]["holdout"]["confirmed"]["support"] > 0
    assert (
        restore(out["artifact"], 1, family, "synthetic")(PROBE) == out["card"]["probe"]
    )
    if family == "autoencoder":
        assert out["card"]["fit_rows"] == sum(
            r["normal"] for r in snap["parts"]["train"]
        )
    with pytest.raises(ValueError):
        restore(out["artifact"], 2, family, "synthetic")
    with pytest.raises(ValueError):
        restore({**out["artifact"], "features": "v0"}, 1, family, "synthetic")


def test_fixed_holdout_and_fresh_cutoff():
    base = data()
    fixed = base["parts"]["holdout"]
    keys = [r["key"] for r in fixed]
    cutoff = base["parts"]["fresh"][-1]["at"]
    parts = partition(fixture(120), "logistic", keys, cutoff)
    assert parts["holdout"] == fixed and min(r["at"] for r in parts["fresh"]) > cutoff
    assert not set(keys).intersection(r["key"] for r in parts["train"] + parts["tune"])
    with pytest.raises(Skip):
        partition(fixture(110), "logistic", keys, cutoff)
    with pytest.raises(Skip):
        partition(fixture(120), "logistic", ["changed"], cutoff)
    with pytest.raises(Skip):
        partition([], "logistic", [], 0)
    with pytest.raises(Skip):
        partition([dict(r, normal=False) for r in fixture(100)], "autoencoder", [], 0)


def test_data_quality_reproducibility_and_bad_candidate():
    rows = fixture(100)
    rows[-1]["key"] = rows[0]["key"]
    with pytest.raises(Skip):
        partition(rows, "logistic", [], 0)
    rows = fixture(100)
    for row in rows[-20:]:
        row["sample"]["x"][2] = 1699
    assert drift(rows)["status"] == "shift"
    a = train(data())
    b = train(data(), a["artifact"])
    assert digest(data()) == a["artifact"]["snapshot"]
    assert a["artifact"] == b["artifact"] and b["champion"] and not b["reasons"]
    poor = copy.deepcopy(a["candidate"])
    poor["holdout"]["macro_f1"] = 0
    poor["fresh"]["fpr"] = 1
    reasons = decision(poor, b["champion"], POLICY["max_rss_mb"] + 1)
    assert all(
        any(word in r for r in reasons)
        for word in ("regression", "memory", "false positive", "macro F1")
    )
    bad = data()
    bad["parts"]["fresh"][0]["sample"]["x"][1] += 1
    with pytest.raises(ValueError):
        train(bad)


def test_only_authenticated_pinned_scoring(monkeypatch, tmp_path):
    token = secrets.token_urlsafe(40)
    monkeypatch.setenv("SIEM_INFERENCE_TOKEN", token)
    monkeypatch.setenv("SIEM_TRAINING_ROOT", str(tmp_path))
    monkeypatch.setenv("SIEM_MODEL_PINS", "{}")
    meta = train(data())["artifact"]
    version = store(meta)
    payload = dict(
        workspace=1,
        version=version,
        source="synthetic",
        family="logistic",
        features=FEATURES,
        sample=PROBE,
    )
    # A cold score must not import the training CLI within the request deadline.
    monkeypatch.setitem(sys.modules, "ml.continuous", None)
    with TestClient(create_app()) as client:
        assert client.post("/v1/triage", json=payload).status_code == 401
        client.headers.update({"Authorization": "Bearer " + token})

        def send(**extra):
            return client.post("/v1/triage", json={**payload, **extra})

        assert send().json()["version"] == version
        assert send(workspace=2).status_code == 503
        assert send(version="../").status_code == 422
        assert send(sample=dict(**PROBE, secret="omit")).status_code == 422
        (tmp_path / version).write_text("{}")
        assert send().status_code == 503
        with pytest.raises(ValueError):
            load(version)


def test_reviewed_hosts_are_disjoint_and_chronological():
    rows = fixture(420)
    parts = partition(rows, "logistic", [], 0, separate_hosts=True)
    fit = parts["train"] + parts["tune"]
    test = parts["holdout"] + parts["fresh"]
    assert max(r["at"] for r in fit) < min(r["at"] for r in test)
    assert {r["host"] for r in fit}.isdisjoint(r["host"] for r in test)
    keys = [r["key"] for r in parts["holdout"]]
    new = partition(fixture(540), "logistic", keys, test[-1]["at"], separate_hosts=True)
    assert parts["holdout"] == new["holdout"]
    with pytest.raises(Skip, match="separate held-out"):
        partition(
            [dict(r, host=rows[0]["host"]) for r in rows],
            "logistic",
            [],
            0,
            separate_hosts=True,
        )
    parts["fresh"][0]["host"] = fit[0]["host"]
    with pytest.raises(ValueError):
        train(snapshot(1, "local", "logistic", parts))
