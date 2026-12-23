"""Phase 12 operator workflow with disposable, synthetic inputs only."""

import re
import subprocess

from playwright.sync_api import expect


def exercise(page, state, identity, mail, workspace):
    page.set_default_timeout(25000)

    def click(label, role="link"):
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
        page.get_by_role(role, name=label, exact=True).click()

    def seen(label):
        page.get_by_text(label, exact=True).filter(visible=True).first.wait_for()

    def fit(width):
        page.set_viewport_size({"width": width, "height": 844})
        assert page.evaluate(
            "document.documentElement.scrollWidth <= window.innerWidth"
        )

    for label in ("first", "change", "change"):
        subprocess.run(
            [
                "python",
                "-m",
                "python_agent.network",
                "--state",
                str(state),
                "--fixture",
                f"tests/fixtures/network-{label}.json",
            ],
            check=True,
        )
    click("Overview")
    seen("Network Identity")
    click("Agent details")
    page.get_by_text("MAC history, IPv6 and public addresses", exact=True).click()
    seen("Permanent MAC · OS")
    seen("Stale")
    seen("Failed")
    expect(page.get_by_label("Identity interface")).to_have_value(re.compile(".+"))
    fit(320)
    fit(1360)
    click("Identity history")
    seen("Before")
    seen("After")
    print(
        "PASS identity overview, fixture history, stale egress and responsive details",
        flush=True,
    )
    from synthetic_inventory import sample

    click("Asset approvals")
    page.get_by_label("Exact IP").fill("192.0.2.20")
    page.get_by_label("Synthetic fixture").check()
    page.get_by_label("I own this").check()
    click("Approve target", "button")
    seen("Target approved")
    click("Services")
    for second in (False, True, True):
        page.get_by_label("Nmap XML").set_input_files(
            dict(name="sample.xml", mimeType="application/xml", buffer=sample(second))
        )
        with page.expect_response(
            lambda r: "/reports/?asset=" in r.url and r.request.method == "POST"
        ) as response:
            click("Import report", "button")
        assert response.value.ok
        seen("newly open" if second else "first observed")
    seen("Already imported")
    for label in ("confirmed closure", "not observed", "service changed"):
        seen(label)
    fit(320)
    fit(1360)
    print(
        "PASS authorized report imports, deduplication and service comparison",
        flush=True,
    )
    click("Network map")
    seen("1 newly open")
    seen("default gateway")
    expect(page.locator("main")).not_to_contain_text("reply at hop 2")
    page.get_by_role("button", name="List view").focus()
    page.keyboard.press("Enter")
    seen("Graph view")
    fit(320)
    fit(1360)
    click("Open service alerts")
    click("Inspect evidence")
    seen("Closed → open")
    click("Review with AI Analyst")
    click("Explain finding", "button")
    seen("Observation")
    seen("Evidence only")
    click("Who made this change?", "button")
    seen("Insufficient evidence")
    click("Return to alert")
    seen("Closed → open")
    click("Compare reports")
    seen("newly open")
    print("PASS map to service finding and exact evidence pair", flush=True)
    click("Route hops")
    seen("No reply")
    subprocess.run(["python", "services/django/manage.py", "index_events"], check=True)
    click("Flow history")
    seen("5 matching flows")
    page.get_by_label("Historical run").select_option(index=1)
    seen("No traffic observed in this capture.")
    print(
        "PASS topology evidence, missing hop, keyboard list and indexed flow runs",
        flush=True,
    )

    click("Change planning")
    for kind in ("inventory", "simulation"):
        page.get_by_label("Activity", exact=True).select_option(kind)
        start = page.evaluate(
            "() => {const d=new Date(Date.now()+6000);return new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,19)}"
        )
        page.get_by_label("Start", exact=True).fill(start)
        with page.expect_response(
            lambda r: r.url.endswith("/schedules/") and r.request.method == "POST"
        ) as response:
            click("Propose schedule", "button")
        assert response.value.ok
        key = response.value.json()["id"]
        cmd = [
            "python",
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
        )
        subprocess.run(cmd, check=True)
        page.reload()
        if kind == "inventory":
            seen("Inventory evidence")
        else:
            seen("Simulation only · rollback verified · Physical restoration unknown")
    fit(320)
    fit(1360)
    print(
        "PASS scheduled fixture inventory, local approval, simulation and rollback",
        flush=True,
    )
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
    click("Network map")
    seen("1 newly open")

    def masked():
        for value in ("10.20.", "192.0.2.", "2001:db8", "02:00:", "40501"):
            expect(page.locator("main")).not_to_contain_text(value)

    masked()
    click("Open service alerts")
    click("Inspect evidence")
    seen("Closed → open")
    masked()
    click("Review with AI Analyst")
    click("Explain finding", "button")
    seen("Observation")
    masked()
    print("PASS restricted role map, alert, cited fallback and abstention", flush=True)
