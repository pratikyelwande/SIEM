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
    page.goto("/agents/" + vm["id"] + "/health")
    page.set_viewport_size(dict(width=360, height=830))
    trigger = page.get_by_role("button", name="Simulate MAC now")
    dialog = page.get_by_role("dialog", name="One-time MAC simulation")
    trigger.click()
    submit = dialog.get_by_role("button", name="Request one simulation")
    submit.wait_for()
    assert submit.is_disabled() and vm["name"] in dialog.inner_text()
    dialog.get_by_label("I have permission").check()
    writes = []

    def record(req):
        if req.method == "POST":
            writes.append(req.url)

    page.on("request", record)
    submit.click()

    def pending():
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

    row = pending()
    page.remove_listener("request", record)
    assert len(writes) == 1 and writes[0].endswith(f"/agents/{vm['id']}/changes/")
    key = row["request_id"]
    dialog.get_by_role("button", name="Close", exact=True).click()
    trigger.click()
    page.get_by_role("button", name="Copy simulation command").wait_for()
    assert dialog.evaluate("el => el.scrollWidth <= el.clientWidth")
    assert not submit.count()
    assert (
        "--simulate-once" in page.locator("article").filter(has_text=key).inner_text()
    )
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
    article = page.locator("article").filter(has_text=key)
    article.get_by_text("Restoration verified", exact=True).wait_for()
    assert (
        "Rollback verified" in article.inner_text()
        and row["proposed"]["address"] in article.inner_text()
    )
    dialog.get_by_role("link", name="All tests and history").click()
    page.set_viewport_size(dict(width=1360, height=830))
    if page.get_by_label("Environment").input_value() != "simulator":
        raise ValueError("Only the in-memory simulator is permitted")
    page.get_by_label("I understand the risks", exact=False).check()
    page.get_by_role("button", name="Request test").click()
    cancelled = pending()
    article = page.locator("article").filter(has_text=cancelled["request_id"])
    article.get_by_role("button", name="Cancel test").click()
    article.get_by_text("Cancelled", exact=True).wait_for()
    print(
        "PASS one-time dialog, no schedule, reopen, observed profile, verified rollback and cancellation"
    )


def test(page):
    def link(label):
        if label in {
            "Asset approvals",
            "Packet simulator",
            "Flow history",
            "Route hops",
            "Service alerts",
        }:
            picker = page.get_by_label("More network views", exact=True)
            if page.viewport_size["width"] <= 760:
                picker = page.get_by_label("Network view", exact=True)
            picker.select_option(label=label)
            return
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
    page.goto("/assessment")
    address = page.get_by_label("Target IP", exact=True)
    review = page.get_by_role("button", name="Review ports")
    table = page.get_by_role("table", name="Port observations")

    def tab(title):
        return page.get_by_role("tab", name=title, exact=True)

    see("Matching observations · 2")
    assert address.input_value() == "192.0.2.20"
    assert table.get_by_role("columnheader").all_text_contents() == [
        "Port",
        "Protocol",
        "State",
        "Service",
        "Version",
        "Change",
    ]
    tab("Services").click()
    page.locator(".report-item").filter(has_text="https").click()
    assert table.locator("tbody tr").count() == 1
    assert table.locator("tbody th").inner_text() == "443"
    tab("Report output").click()
    assert "TCP/443" in page.locator(".report-output pre").inner_text()
    tab("Host details").click()
    see("Example Linux (64% confidence)")
    tab("Reports").click()
    page.locator(".report-history button").nth(1).click()
    see("Matching observations · 3")
    page.get_by_text("Historical report", exact=False).wait_for()
    tab("Topology").click()
    page.get_by_text("No reply", exact=False).first.wait_for()
    tab("Hosts").click()
    page.get_by_label("Filter hosts on this page").fill("invalid")
    see("No matches on this page.")
    page.get_by_label("Filter hosts on this page").fill("")
    page.locator(".report-item").filter(has_text="192.0.2.20").click()
    see("Matching observations · 2")
    page.get_by_role("button", name="Clear", exact=True).click()
    assert not address.input_value() and not table.count()
    print(
        "PASS host and service browsing, port table, report output, OS, history and topology",
        flush=True,
    )
    address.fill("192.0.2.0/24")
    review.click()
    see("Enter one IPv4 or IPv6 address.")
    address.fill("192.0.2.20")
    with page.expect_response(
        lambda r: r.url.endswith(root + "assets/lookup/")
    ) as match:
        review.click()
    assert match.value.ok and match.value.json()["fixture"]
    assert match.value.request.post_data_json == {"target": "192.0.2.20"}
    assert "192.0.2.20" not in page.url
    see("Matching observations · 2")
    page.set_viewport_size(dict(width=360, height=830))
    page.get_by_label("Assessment view").wait_for()
    assert not page.get_by_role("button", name="Port review", exact=True).is_visible()
    page.get_by_role("button", name="Browse hosts and services").click()
    page.locator(".report-item").filter(has_text="192.0.2.20").click()
    see("Matching observations · 2")
    for mode, label, port in (
        ("Newly open ports", "newly open", 80),
        ("Confirmed closures", "confirmed closure", 22),
        ("Unobserved ports", "not observed", 8080),
    ):
        page.get_by_role("combobox", name="Profile", exact=True).select_option(
            label=mode
        )
        table.get_by_text(label, exact=True).wait_for()
        assert table.locator("tbody th").inner_text() == str(port)
        assert table.locator("tbody td").first.inner_text() == "TCP"
        see("Matching observations · 1")
        assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth")
    address.fill("192.0.2.21")
    assert not page.get_by_text("Matching observations", exact=False).count()
    review.click()
    see("No active approval for this IP in this workspace.")
    page.set_viewport_size(dict(width=1360, height=830))
    page.get_by_role("button", name="Import Nmap XML").click()
    page.get_by_label("Nmap XML").wait_for()
    print(
        "PASS offline IP lookup, narrow layout, profiles, invalid and unapproved IPs",
        flush=True,
    )
    page.goto("/network")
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
    with page.expect_response(
        lambda r: "/analysis/service/" in r.url and r.request.method == "POST"
    ) as result:
        page.get_by_role("button", name="Explain finding").click()
    assert result.value.ok
    assessment = result.value.json()
    assert assessment["fixture"] and len(assessment["citations"]) == 2
    assert assessment["citations"][0]["id"] != assessment["citations"][1]["id"]
    if assessment["status"] == "grounded":
        assert assessment["inference"]
        see("Cited assessment")
    else:
        assert assessment["status"] == "evidence_only" and not assessment["inference"]
        see("Evidence only")
    see("Observation")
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
    page.get_by_text("Tunnel and connection details", exact=True).click()
    assert page.get_by_role("button", name="Open native VPN controls").is_disabled()
    link("Plan MAC change")
    page.get_by_label("Requested MAC").wait_for()
    page.goto("/agents/" + vm["id"] + "/health")
    if os.environ.get("SIEM_OPS_PLAN") == "yes":
        link("Plan MAC change")
        field = page.get_by_label("Requested MAC")
        field.wait_for()
        target = page.locator('select[name="interface"] option:checked').inner_text()
        if not target.startswith(vm["name"]) or not target.endswith(" · fixture"):
            raise ValueError("Expected the synthetic VM interface")
        submit = page.locator('form button[type="submit"]')
        page.set_viewport_size(dict(width=360, height=830))
        page.get_by_role("button", name="Switch to light theme").click()
        field.fill("ff:ff:ff:ff:ff:ff")
        submit.click()
        see("Choose a nonzero unicast MAC.")
        page.get_by_role("button", name="Randomize MAC").click()
        mac = field.input_value()
        page.get_by_label("Reason", exact=True).fill("Fixture approval")

        def fill_time(name, offset):
            value = page.evaluate(
                "(offset) => {const d=new Date(Date.now()+offset);return new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,19)}",
                offset,
            )
            page.locator('input[name="' + name + '"]').fill(value)

        fill_time("start", 5000)
        fill_time("end", 20000)
        with page.expect_response(
            lambda r: r.url.endswith("/windows/") and r.request.method == "POST"
        ) as reply:
            submit.click()
        assert reply.value.ok and reply.value.json()["requested"] == mac
        page.locator(".plan-readings").filter(has_text=mac).first.wait_for()
        assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth")
        page.reload()
        page.locator(".plan-readings").filter(has_text=mac).first.wait_for()
        assert page.locator("html").get_attribute("data-theme") == "light"
        page.get_by_role("button", name="Switch to dark theme").click()
        page.set_viewport_size(dict(width=1360, height=830))
        print(
            "PASS fixture-only MAC plan, invalid value, saved request, narrow layout and persisted theme",
            flush=True,
        )
        page.goto("/agents/" + vm["id"] + "/health")
    scheduled = os.getenv("SIEM_OPS_SIMULATION") == "yes"
    once = os.getenv("SIEM_OPS_IMMEDIATE") == "yes"
    if scheduled or once:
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
    if once:
        immediate(page, vm, state)
        page.goto("/agents/" + vm["id"] + "/health")
    link("Schedule MAC simulation")
    page.get_by_text("Simulator preview", exact=False).wait_for()
    assert page.get_by_label("Activity", exact=True).input_value() == "simulation"
    target = page.locator('select[name="interface"] option:checked').inner_text()
    assert target.startswith(vm["name"]) and target.endswith(" · fixture")
    if scheduled:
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
