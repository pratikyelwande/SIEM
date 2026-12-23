"""Run against the isolated fixture environment with a signed-in test operator."""

import os
import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright
from synthetic_inventory import sample


def test(page):
    def link(label):
        page.get_by_role("link", name=label, exact=True).click()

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
    link("Review with AI Analyst")
    page.get_by_role("button", name="Explain finding").click()
    see("Evidence only")
    print(
        "PASS packet simulation, route gaps, keyboard map, scoped finding and cited review"
    )
    if os.getenv("SIEM_OPS_INCIDENTS") == "yes":
        rows = page.request.get("/api/v1/incidents/").json()["results"]
        for kind in ("service_open", "memory_sustained", "cpu_spike"):
            incident = next(
                x for x in rows if x["agent_id"] == vm["id"] and x["detector"] == kind
            )
            page.goto("/incidents/" + incident["id"])
            link("Ask AI Analyst")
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
        page.goto("/agents/" + vm["id"] + "/health")
        see("Configure monitoring")
        print(
            "PASS resource and service incidents, cited evidence, version abstention and monitoring"
        )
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
