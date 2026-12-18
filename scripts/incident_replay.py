"""Helpers for the opt-in browser smoke test in smoke_replay.py."""

import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path

from playwright.sync_api import expect


def benchmark(path):
    manifest = json.loads(Path("ml/datasets/sources.json").read_text())
    root = Path(".local/data")
    for name in ("LOGHUB-LICENSE", "bgl.log"):
        if (
            hashlib.sha256((root / name).read_bytes()).hexdigest()
            != manifest[name]["sha256"]
        ):
            raise ValueError("Unexpected benchmark input or license")
    # Same chronological holdout and feature terms as ml.data and ml.common.
    # Exclude raw labels, severity, host identifiers and remaining message text.
    lines = (root / "bgl.log").read_text().splitlines()[1600:]
    with path.open("x") as output:
        for line in lines:
            fields = line.split(maxsplit=9)
            when = (
                datetime.fromtimestamp(int(fields[1]), UTC)
                .isoformat()
                .replace("+00:00", "Z")
            )
            row = dict(
                observed_at_utc=when,
                event_type=f"bgl.{fields[6]}.{fields[7]}",
                severity="info",
                message=" ".join(re.findall("[a-z]+", fields[9].lower())[:3]),
            )
            print(json.dumps(row), file=output)


def exercise(page, state, agent, identity):
    def get(path):
        result = page.request.get("http://127.0.0.1:5173/api/v1/" + path)
        if not result.ok:
            raise RuntimeError(f"Unexpected status {result.status} on {path}")
        return result.json()

    def click(name, role="button"):
        page.get_by_role(role, name=name, exact=True).click()

    model = json.loads(Path("docs/ml/transformer-v1.json").read_text())["models"][
        "transformer"
    ]
    if os.environ.get("SIEM_TRANSFORMER_VERSION") != model["version"]:
        raise ValueError("Use the reviewed Phase 5 version for this regression test")
    sample = state / "heldout.jsonl"
    benchmark(sample)
    for _ in range(4):
        subprocess.run([*agent, "--fixture", str(sample)], check=True)
    subprocess.run(agent, check=True)
    # Re-submit both the label-free benchmark and synthetic auth with identical IDs.
    for path in (sample, Path("tests/fixtures/auth-series.jsonl")):
        copy = state / ("repeat-" + path.name)
        shutil.copyfile(path, copy)
        if path != sample:
            subprocess.run([*agent, "--fixture", str(path)], check=True)
        for _ in range(4 if path == sample else 1):
            subprocess.run([*agent, "--fixture", str(copy)], check=True)
        subprocess.run(agent, check=True)
    manage = ["python", "services/django/manage.py"]
    for _ in range(5):
        subprocess.run([*manage, "index_events"], check=True)
    # Ensure a missing credential cannot publish a prediction or lose queued work.
    command = [*manage, "score_events"]
    failed = subprocess.run(command, env={**os.environ, "SIEM_INFERENCE_TOKEN": ""})
    assert failed.returncode == 1
    before = get("scoring-jobs/")
    assert before["counts"] == dict(pending=50, running=0, failed=0, complete=2), (
        before["counts"]
    )
    pending = get("scoring-jobs/?state=pending")["results"]
    assert all(
        j["error"] == "Missing internal credential" and j["score"] is None
        for j in pending
    )
    assert get("alerts/")["count"] == 2
    time.sleep(5)
    subprocess.run(command, check=True)
    subprocess.run(command, check=True)
    jobs = get("scoring-jobs/")
    assert jobs["counts"] == dict(pending=0, running=0, failed=0, complete=52), jobs[
        "counts"
    ]
    assert get("events/")["count"] == 409
    alerts = get("alerts/")
    expected = model["test"]["tp"] + model["test"]["fp"]
    assert alerts["count"] == expected + 2, alerts["count"]
    bgl = [a for a in alerts["results"] if a["job"]["detector"] == "transformer"]
    assert len(bgl) == expected
    for a in bgl:
        job = a["job"]
        detail = get(f"alerts/{a['id']}/")
        assert [row["event_id"] for row in detail["evidence"]] == job["event_ids"]
        assert len(job["event_ids"]) == 8 and job["agent_id"] == identity
        assert (
            job["version"] == model["version"]
            and job["score"] >= job["threshold"] == model["threshold"]
        )
        incident = get(f"incidents/{a['incident_id']}/")
        assert any(t["alert_id"] == a["id"] for t in incident["timeline"]["results"])
    print(
        f"Verified {len(bgl)} benchmark alerts and 2 rule alerts in {get('incidents/')['count']} incidents",
        flush=True,
    )
    click("Scoring", "link")
    page.get_by_text("52 complete", exact=True).wait_for()
    click("Next")
    page.get_by_text("Page 2 of 3", exact=True).wait_for()
    click("Alerts", "link")
    page.get_by_role("link", name="View evidence").first.click()
    expect(page.locator("ol code")).to_have_count(8)
    expect(page.locator("main")).to_contain_text(model["version"])
    click("Review incident", "link")
    page.get_by_text("Timeline · Newest first").wait_for()
    click("Incidents", "link")
    click("Authentication rule · Fixture", "link")
    expect(page.get_by_role("link", name="View evidence")).to_have_count(2)
    click("Claim incident")
    page.get_by_role("button", name="Resolve incident").wait_for()
    page.get_by_label("Assessment").select_option("uncertain")
    page.get_by_label("Note (optional)").fill("Review synthetic auth fixture")
    click("Save feedback")
    page.get_by_text("Review synthetic auth fixture", exact=True).wait_for()
    click("Resolve incident")
    page.get_by_role("button", name="Reopen incident").wait_for()
    page.reload()
    page.get_by_role("button", name="Reopen incident").wait_for()
    expect(
        page.get_by_text("Review synthetic auth fixture", exact=True)
    ).to_be_visible()
    print(
        "PASS browser pagination, evidence, ownership, feedback, resolution and reload"
    )
