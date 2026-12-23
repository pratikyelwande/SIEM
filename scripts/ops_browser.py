"""Run against the isolated fixture environment with a signed-in test operator."""

import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright
from synthetic_inventory import sample


def immediate(page, vm, state):
    # Keep the one-use policy separate from any existing local authorization.
    page.goto("/agents/" + vm["id"] + "/lab")

    def propose():
        if page.get_by_label("Environment").input_value() != "simulator":
            raise ValueError("Only the in-memory simulator is permitted")
        page.get_by_label("I understand the risks", exact=False).check()
        page.get_by_role("button", name="Request test").click()
        page.get_by_text("Awaiting local approval", exact=True).wait_for()
        results = page.request.get(
            "/api/v1/network/agents/" + vm["id"] + "/changes/"
        ).json()["results"]
        (row,) = [r for r in results if r["status"] == "requested"]
        if (
            row["agent_id"] != vm["id"]
            or row["backend"] != "simulator"
            or row["cycles"] != 1
        ):
            raise ValueError("Simulator scope mismatch.")
        return row

    row = propose()
    key = row["request_id"]
    with tempfile.TemporaryDirectory(dir=state) as private:
        folder = Path(private)
        with (
            sqlite3.connect(
                (state / "state.sqlite3").as_uri() + "?mode=ro", uri=True
            ) as src,
            sqlite3.connect(folder / "state.sqlite3") as dst,
        ):
            src.backup(dst)
        (folder / "state.sqlite3").chmod(0o600)
        policy = {
            k: row[k]
            for k in (
                "request_id",
                "profile",
                "interface",
                "backend",
                "cycles",
                "interval_seconds",
            )
        }
        with (folder / "lab-approval.json").open("x") as output:
            json.dump(policy, output)
        (folder / "lab-approval.json").chmod(0o600)
        cmd = [
            sys.executable,
            "-m",
            "python_agent.lab",
            "--state",
            private,
            "--request",
            key,
        ]
        assert "Dry run" in subprocess.check_output(cmd, text=True, timeout=20)
        subprocess.run(
            [*cmd, "--approve"],
            input=f"APPROVE simulator {key}\n",
            text=True,
            check=True,
            timeout=60,
            stdout=subprocess.DEVNULL,
        )
    page.get_by_role("button", name="Refresh", exact=True).click()
    article = page.locator("article").filter(has_text=key)
    article.get_by_text("Restoration verified", exact=True).wait_for()
    assert (
        "Rollback verified" in article.inner_text()
        and row["proposed"]["address"] in article.inner_text()
    )
    cancelled = propose()
    article = page.locator("article").filter(has_text=cancelled["request_id"])
    article.get_by_role("button", name="Cancel test").click()
    article.get_by_text("Cancelled", exact=True).wait_for()
    print(
        "PASS immediate simulator dry run, observed profile, verified rollback and cancellation"
    )


def test(page):
    def link(label):
        page.get_by_role("link", name=label, exact=True).first.click()

    def see(text):
        page.get_by_text(text, exact=True).filter(visible=True).first.wait_for()

    page.goto("/network")
    for key, val in login.items():
        page.get_by_label(key, exact=True).fill(val)
    page.get_by_role("button", name="Sign in", exact=True).click()
    link("Asset approvals")
    page.get_by_label("Exact IP").wait_for()
    agents = page.request.get("/api/v1/agents/").json()["results"]
    vm = next(a for a in agents if a["name"] == "Fixture · Linux VM")
    root = f"/api/v1/network/workspaces/{vm['workspace_id']}/"
    if page.request.get(root + "assets/").json()["count"] == 0:
        page.get_by_label("Exact IP").fill("192.0.2.20")
        page.get_by_label("Linked agent").fill(vm["id"])
        page.get_by_label("New exposure").select_option("unexpected")
        page.get_by_label("reachability").select_option("internal")
        page.get_by_label("role", exact=True).select_option("web")
        page.get_by_label("Synthetic fixture").check()
        page.get_by_label("I own this").check()
        page.get_by_role("button", name="Approve target").click()
        see("Target approved")
    link("Services")
    for i, second in enumerate((False, True, True)):
        xml = sample(second).replace(
            b"</host>", b'<os><osmatch name="Example Linux" accuracy="64"/></os></host>'
        )
        page.get_by_label("Nmap XML").set_input_files(
            dict(name="sample.xml", mimeType="application/xml", buffer=xml)
        )
        with page.expect_response(
            lambda r: "reports/?asset=" in r.url and r.request.method == "POST"
        ) as res:
            page.get_by_role("button", name="Import report").click()
        assert res.value.ok
        if i == 2:
            assert res.value.json()["reports"][0]["duplicate"]
    for label in ("newly open", "confirmed closure", "not observed"):
        see(label)
    print(
        "PASS approved fixture comparison, confirmed changes, omission and deduplication",
        flush=True,
    )
    link("Packet simulator")
    page.get_by_role("button", name="Filtered", exact=True).click()
    see("1,000 ms · Timeout")
    if os.getenv("SIEM_OPS_FLOWS") == "yes":
        link("Route hops")
        page.get_by_text("No reply", exact=False).first.wait_for()
        link("Flow history")
        see("5 matching flows")
        page.get_by_label("Historical run").select_option(index=1)
        see("No traffic observed in this capture.")
        print("PASS indexed flow history and empty capture", flush=True)
    link("Network map")
    page.get_by_text("No reply", exact=False).first.wait_for()
    page.get_by_role("button", name="List view").focus()
    page.keyboard.press("Enter")
    see("Graph view")
    for width in (360, 1360):
        page.set_viewport_size(dict(width=width, height=844))
        assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth")
    link("Open service alerts")
    link("Inspect evidence")
    see("Closed → open")
    if os.getenv("SIEM_OPS_INCIDENTS") == "yes":
        link("Review service incident")
        link("Ask AI Analyst")
        see("R2 · Compare reports")
        page.go_back()
        page.go_back()
    link("Review with AI Analyst")
    page.get_by_role("button", name="Explain finding").click()
    see("Evidence only")
    print(
        "PASS packet simulation, route gaps, keyboard map, scoped finding and cited review"
    )
    if os.getenv("SIEM_OPS_INCIDENTS") == "yes":
        alert_rows = page.request.get("/api/v1/alerts/").json()["results"]
        for kind in ("service_open", "memory_sustained", "cpu_spike"):
            alert_row = next(
                x
                for x in alert_rows
                if x["job"]["agent_id"] == vm["id"] and x["job"]["detector"] == kind
            )
            page.goto(
                "/analyst/" + alert_row["incident_id"] + "?alert=" + alert_row["id"]
            )
            see("Evidence only")
            see("Verify next")
            see("Insufficient evidence for a CVE match.")
            if kind == "service_open":
                see("R2 · Compare reports")
            for width in (360, 1360):
                page.set_viewport_size(dict(width=width, height=844))
                assert page.evaluate(
                    "document.documentElement.scrollWidth<=window.innerWidth"
                )
            link("E1 · Event evidence")
            link("Review incident")
        page.goto("/findings")
        see("Findings")
        page.goto("/agents/" + vm["id"] + "/health")
        see("Configure monitoring")
        print(
            "PASS resource and service incidents, cited evidence, version abstention and monitoring"
        )
    page.goto("/host")
    page.get_by_role("heading", name="VPN connection", exact=True).wait_for()
    assert page.get_by_role("button", name="Open native VPN controls").is_disabled()
    link("Plan MAC change")
    page.get_by_label("Requested MAC").wait_for()
    page.goto("/agents/" + vm["id"] + "/health")
    link("Schedule MAC simulation")
    page.get_by_text("Simulator preview", exact=False).wait_for()
    assert page.get_by_label("Activity", exact=True).input_value() == "simulation"
    target = page.locator('select[name="interface"] option:checked').inner_text()
    assert target.startswith(vm["name"]) and target.endswith(" · fixture")
    if os.getenv("SIEM_OPS_SIMULATION") == "yes":
        state = Path(os.environ["SIEM_FIXTURE_STATE"]).resolve(strict=True)
        with sqlite3.connect(
            (state / "state.sqlite3").as_uri() + "?mode=ro", uri=True
        ) as db:
            settings = dict(
                db.execute(
                    "SELECT key,value FROM settings WHERE key IN ('id','origin')"
                )
            )
        if settings["id"] != vm["id"] or not settings["origin"].startswith(
            "http://127.0.0.1:"
        ):
            raise ValueError("Only the local disposable VM fixture is permitted")
        start = page.evaluate(
            "() => {const d=new Date(Date.now()+8000);return new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,19)}"
        )
        page.get_by_label("Start", exact=True).fill(start)
        with page.expect_response(
            lambda r: r.url.endswith("/schedules/") and r.request.method == "POST"
        ) as res:
            page.get_by_role("button", name="Propose schedule").click()
        assert res.value.ok
        key = res.value.json()["id"]
        cmd = [
            sys.executable,
            "-m",
            "python_agent.schedule",
            "--state",
            str(state),
            "--schedule",
            key,
        ]
        subprocess.run(
            [*cmd, "--approve", "--watch"],
            input=key + "\n",
            text=True,
            timeout=60,
            check=True,
            stdout=subprocess.DEVNULL,
        )
        subprocess.run(cmd, timeout=20, check=True, stdout=subprocess.DEVNULL)
        job = next(
            j
            for j in page.request.get(root + "schedules/").json()["results"]
            if j["id"] == key
        )
        (run,) = job["runs"]
        assert (
            job["source"] == "fixture"
            and job["kind"] == "simulation"
            and job["agent"] == vm["id"]
        )
        assert (
            run["rollback"] == "verified"
            and run["result"]["observed"]
            != run["result"]["before"]
            == run["result"]["after"]
        )
        page.reload()
        see("Simulation only · rollback verified · Physical restoration unknown")
        print("PASS scheduled VM fixture simulation, rollback and restart", flush=True)
        if os.getenv("SIEM_OPS_IMMEDIATE") == "yes":
            immediate(page, vm, state)

    print("PASS VPN prerequisites, planned window and pinned simulator preview")
    page.get_by_role("button", name="Sign out").click()
    page.get_by_role("button", name="Sign in", exact=True).wait_for()


if __name__ == "__main__":
    if os.getenv("SIEM_DISPOSABLE_TEST") != "yes":
        raise SystemExit("Disposable fixture workspace required.")
    path = Path(os.environ["SIEM_TEST_LOGIN"])
    assert path.stat().st_uid == os.getuid() and not path.stat().st_mode & 0o077
    login = dict(line.split(": ", 1) for line in path.read_text().splitlines())
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        page = browser.new_page(
            base_url=f"http://127.0.0.1:{int(os.environ['SIEM_UI_PORT'])}"
        )
        test(page)
        browser.close()
