"""Opt-in browser test for disposable local services only. Run at repo root."""

import os
import secrets
import shutil
import subprocess
import tempfile
from pathlib import Path
from uuid import UUID

from playwright.sync_api import expect, sync_playwright

if os.environ.get("SIEM_DISPOSABLE_TEST") != "yes":
    raise SystemExit(
        "Requires an isolated, disposable database and index. See docs/native.md."
    )

mail = "fixture-" + secrets.token_hex(6) + "@example.org"
password = secrets.token_hex(12) + "A1!"
workspace = "Fixture-" + secrets.token_hex(6)
with tempfile.TemporaryDirectory() as directory, sync_playwright() as pw:
    state = Path(directory)
    agent = ["python", "-m", "python_agent", "--state", directory]
    identity = str(
        UUID(subprocess.check_output([*agent, "--identity"], text=True).split()[-1])
    )
    browser = pw.chromium.launch(
        executable_path=shutil.which("chromium"), headless=True
    )
    page = browser.new_page(
        base_url=f"http://127.0.0.1:{int(os.getenv('SIEM_UI_PORT', '5187'))}"
    )
    page.set_default_timeout(60000)
    page.goto("/agents")

    def click(name, role="button"):
        page.get_by_role(role, name=name, exact=True).click()

    def fill(name, value):
        page.get_by_label(name, exact=True).fill(value)

    click("Create account", "tab")
    fill("Full name", "Lab tester")
    fill("Email", mail)
    fill("Password", password)
    fill("Confirm password", password)
    click("Create account")
    page.get_by_text("Account created.", exact=False).wait_for()
    subprocess.run(
        [
            "python",
            "services/django/manage.py",
            "grant_access",
            mail,
            workspace,
            "admin",
        ],
        check=True,
    )
    fill("Email", mail)
    fill("Password", password)
    click("Sign in")
    page.get_by_role("button", name="Register agent").wait_for()
    if os.environ.get("SIEM_OVERVIEW_TEST") == "yes":
        click("Overview", "link")
        page.get_by_text("No events in this period", exact=True).wait_for()
        page.get_by_text("No alerts in this period", exact=True).wait_for()
        click("Agents", "link")
    page.reload()
    fill("Agent name", "Browser test")
    fill("Agent ID", identity)
    click("Register agent")
    token = page.get_by_label("Token", exact=True).input_value()
    click("Dismiss credential")
    if os.environ.get("SIEM_ADVISORY_TEST") == "only":
        from advisory_replay import exercise

        exercise(page, state, identity, mail, workspace)
        click("Sign out")
        page.get_by_role("button", name="Sign in").wait_for()
        browser.close()
        raise SystemExit(0)
    subprocess.run(
        [
            *agent,
            "--enroll",
            f"http://127.0.0.1:{int(os.getenv('SIEM_DJANGO_PORT', '18014'))}",
        ],
        input=token + "\n",
        text=True,
        check=True,
    )
    if os.getenv("SIEM_PHASE12_TEST") == "yes":
        from phase12_replay import exercise

        exercise(page, state, identity, mail, workspace)
        browser.close()
        raise SystemExit(0)
    sample = Path("tests/fixtures/auth.jsonl")
    replay = state / "duplicate.jsonl"
    shutil.copyfile(sample, replay)
    for path in (sample, replay):
        subprocess.run([*agent, "--fixture", str(path)], check=True)
    subprocess.run(["python", "services/django/manage.py", "index_events"], check=True)
    click("Refresh")
    expect(page.get_by_text("Never", exact=True)).to_have_count(0)
    click("Events", "link")
    for _ in range(10):
        page.get_by_text("pending indexing", exact=False).wait_for()
        if page.get_by_text("2 matching events", exact=True).is_visible():
            break
        page.wait_for_timeout(500)
        click("Refresh")
    page.get_by_text("2 matching events", exact=True).wait_for()
    fill("Search messages", "failed")
    click("Search")
    page.get_by_text("1 matching event", exact=True).wait_for()
    page.get_by_text(
        "Fixture authentication failed for analyst", exact=False
    ).first.click()
    expect(page.locator("pre")).to_contain_text(identity)
    if os.environ.get("SIEM_INCIDENT_TEST") == "yes":
        from incident_replay import exercise

        exercise(page, state, agent, identity)
    if os.environ.get("SIEM_OVERVIEW_TEST") == "yes":
        from overview_replay import exercise

        exercise(page)
    if os.environ.get("SIEM_NETWORK_TEST") == "yes":
        from network_replay import exercise

        exercise(page, state, identity, mail, workspace)
    if os.environ.get("SIEM_HEALTH_TEST") == "yes":
        from health_replay import exercise

        exercise(page, state)
    if os.environ.get("SIEM_LAB_TEST") == "yes":
        from lab_replay import exercise

        exercise(page, state, identity, mail, workspace)
    click("Sign out")
    page.get_by_role("button", name="Sign in").wait_for()
    print(
        "PASS: browser session, registration, heartbeat, deduplication, indexing, search, detail and logout"
    )
    browser.close()
