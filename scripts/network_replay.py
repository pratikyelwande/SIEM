"""Opt-in synthetic fixture path for the disposable browser smoke test."""

import subprocess

from playwright.sync_api import expect


def exercise(page, state, identity, mail, workspace):
    cli = ["python", "-m", "python_agent.network", "--state", str(state)]
    manage = ["python", "services/django/manage.py"]
    for label in ("first", "change", "change"):
        subprocess.run(
            [*cli, "--fixture", "tests/fixtures/network-" + label + ".json"], check=True
        )
    for action in ("index_events", "score_events"):
        subprocess.run([*manage, action], check=True)

    def click(name, role="button"):
        page.get_by_role(role, name=name, exact=True).click()

    def seen(text):
        page.get_by_text(text, exact=True).first.wait_for()

    def network(path):
        response = page.request.get("http://127.0.0.1:5173/api/v1/network/" + path)
        assert response.ok
        return response.json()

    inventory = network("interfaces/")
    assert inventory["count"] == 1
    item = inventory["results"][0]
    assert (
        item["agent_id"] == identity
        and item["current"]["mac"] != item["original"]["mac"]
    )
    history = network(f"interfaces/{item['id']}/history/")
    assert history["count"] == 2
    click("Network", "link")
    seen("Unknown hop")
    seen("Incomplete · 2 dropped packets")
    seen("5 matching flows")
    page.get_by_label("Protocol", exact=True).select_option("tcp")
    seen("3 matching flows")
    page.get_by_label("Observation", exact=True).select_option(index=1)
    seen("No traffic observed in this capture.")
    click("Set current as baseline")
    click("Confirm baseline")
    seen("Current snapshot is the active baseline.")
    updated = network("interfaces/")["results"][0]
    assert (
        updated["original"] == item["original"]
        and updated["baseline"] == item["current"]
    )
    click("Alerts", "link")
    alert = page.get_by_role("listitem").filter(has_text="Network identity rule")
    expect(alert).to_have_count(1)
    alert.get_by_role("link", name="View evidence").click()
    click("View identity change", "link")
    seen("Before")
    seen("After")
    seen("5 matching flows")
    assert history["results"][0]["event_id"] in page.url
    page.set_viewport_size({"width": 390, "height": 844})
    expect(page.get_by_role("heading", name="Network", exact=True)).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    page.set_viewport_size({"width": 1280, "height": 800})
    subprocess.run([*manage, "grant_access", mail, workspace, "analyst"], check=True)
    page.reload()
    seen("Analyst access · Addresses and ports are masked.")
    seen("5 matching flows")
    for value in ("10.20.", "192.0.2.", "2001:db8", "02:00:", "40501"):
        expect(page.locator("main")).not_to_contain_text(value)
    expect(page.get_by_role("button", name="Set current as baseline")).to_have_count(0)
    print(
        "PASS network replay, analyst masking, scoped history, baseline, flow filters, route gaps, incident evidence and mobile layout"
    )
