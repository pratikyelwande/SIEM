"""End-to-end replay using only the in-memory simulator."""

import json
import subprocess
from uuid import UUID

from playwright.sync_api import expect


def exercise(page, state, identity, mail, workspace):
    page.get_by_role("navigation").get_by_role(
        "link", name="Agents", exact=True
    ).click()
    page.get_by_role("link", name="Lab tests", exact=True).click()
    submit = page.get_by_role("button", name="Request test")
    expect(submit).to_be_disabled(timeout=20000)
    expect(page.get_by_label("Environment")).to_have_value("simulator")
    page.get_by_label("I understand the risks", exact=False).check()
    submit.click()
    page.get_by_text("Awaiting local approval", exact=True).wait_for()
    base = f"http://127.0.0.1:5173/api/v1/network/agents/{identity}/changes/"
    (row,) = page.request.get(base).json()["results"]
    if (
        row["backend"] != "simulator"
        or row["cycles"] != 1
        or row["agent_id"] != identity
    ):
        raise ValueError("Refusing anything except the simulator fixture.")
    key = str(UUID(row["request_id"]))
    cli = ["python", "-m", "python_agent.lab", "--state", str(state), "--request", key]
    preview = subprocess.check_output(cli, text=True)
    assert "Dry run" in preview and key in preview
    policy = {
        k: row[k]
        for k in (
            "request_id",
            "backend",
            "interface",
            "profile",
            "cycles",
            "interval_seconds",
        )
    }
    path = state / "lab-approval.json"
    path.write_text(json.dumps(policy))
    path.chmod(0o600)
    approval = subprocess.run(
        [*cli, "--approve"],
        input=f"APPROVE simulator {key}\n",
        text=True,
        capture_output=True,
        check=True,
    )
    assert "Cycle 1" in approval.stdout
    page.get_by_role("button", name="Refresh").click()
    page.get_by_text("Restoration verified", exact=True).wait_for()
    expect(page.locator("article")).to_contain_text("Rollback verified")
    expect(page.locator("article")).to_contain_text(row["proposed"]["address"])
    expect(submit).to_be_disabled()
    page.get_by_label("I understand the risks", exact=False).check()
    submit.click()
    page.get_by_role("button", name="Cancel test").click()
    page.get_by_text("Cancelled", exact=True).wait_for()
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    page.set_viewport_size({"width": 1280, "height": 800})
    subprocess.run(
        [
            "python",
            "services/django/manage.py",
            "grant_access",
            mail,
            workspace,
            "analyst",
        ],
        check=True,
    )
    page.reload()
    page.get_by_text("Read-only history", exact=False).wait_for()
    expect(submit).to_have_count(0)
    expect(page.locator("main")).not_to_contain_text(row["proposed"]["address"])
    expect(page.locator("main")).not_to_contain_text(row["original"]["mac"])
    expect(page.locator("main")).to_contain_text("Rollback verified")
    print(
        "PASS lab proposal, local dry run and simulation, restoration, cancellation, mobile and analyst history"
    )
