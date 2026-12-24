"""Synthetic data only. Run with a disposable local database and no competing worker."""

import os
import secrets
import shutil
import subprocess

from playwright.sync_api import expect, sync_playwright

if os.environ.get("SIEM_DISPOSABLE_TEST") != "yes":
    raise SystemExit("Use the disposable setup in docs/learning.md.")


def manage(*args):
    return subprocess.check_output(
        ["python", "services/django/manage.py", *args], text=True
    ).strip()


workspace, name, _ = manage("learning_demo").split()
email = "training-" + secrets.token_hex(6) + "@example.org"
password = secrets.token_hex(12) + "A1!"
base = f"http://127.0.0.1:{int(os.getenv('SIEM_UI_PORT', '5187'))}"
path = f"{base}/api/v1/workspaces/{workspace}/learning/logistic/"
with sync_playwright() as pw:
    browser = pw.chromium.launch(
        executable_path=shutil.which("chromium"), headless=True
    )
    page = browser.new_page()
    page.set_default_timeout(60000)
    page.on("dialog", lambda dialog: dialog.accept())

    def state():
        result = page.request.get(path)
        assert result.ok
        data = result.json()
        assert data["source"] == "synthetic"
        return data

    def click(label, role="button"):
        page.get_by_role(role, name=label, exact=True).click()

    def wait(text):
        page.get_by_text(text, exact=False).first.wait_for()

    def fill(key, value):
        page.get_by_label(key, exact=True).fill(value)

    page.goto(base + "/agents")
    click("Create account", "tab")
    fill("Full name", "Fixture operator")
    fill("Email", email)
    fill("Password", password)
    fill("Confirm password", password)
    click("Create account")
    wait("Account created.")
    manage("grant_access", email, name, "admin")
    fill("Email", email)
    fill("Password", password)
    click("Sign in")
    click("Models", "link")
    wait("No training runs yet")
    page.get_by_label("Enable training").check()
    click("Save policy")
    wait("Training · Enabled")

    def release(generation):
        click("Queue evaluation")
        page.locator("article").first.get_by_role(
            "heading", name="Queued", exact=False
        ).wait_for()
        assert state()["results"][0]["status"] == "queued"
        print(manage("train_models"))
        before = state()
        run = before["results"][0]
        assert run["status"] == "completed" and run["model"]["verdict"] == "passed"
        assert run["model"]["compared"] == (before["active"] or "")
        click("Refresh")
        wait("Fixed · Candidate")
        if generation == 2:
            wait("Recent · Champion")
        click("Approve candidate")
        wait("Generation " + str(generation))
        current = state()["active"]
        assert current == run["model"]["version"]
        page.reload()
        click("Test active model")
        wait("Test score")
        assert state()["checks"][0]["score"] is not None
        print("Reloaded generation", generation, current[:12])
        return current

    first = release(1)
    manage("learning_demo", "--extend", workspace)
    second = release(2)
    assert first != second
    click("Roll back")
    wait("Generation 3")
    page.reload()
    click("Test active model")
    wait("Test score")
    final = state()
    assert (
        final["active"] == first
        and final["deployment_count"] == 3
        and len(final["checks"]) == 2
    )
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    manage("grant_access", email, name, "analyst")
    page.reload()
    wait("Read-only training history")
    for label in ["Approve candidate", "Queue evaluation", "Roll back", "Save policy"]:
        expect(page.get_by_role("button", name=label)).to_have_count(0)
    click("Open navigation")
    click("Sign out")
    page.get_by_role("button", name="Sign in").wait_for()
    browser.close()
    print(
        "PASS two approvals, version-pinned reloads, rollback, mobile and analyst controls"
    )
