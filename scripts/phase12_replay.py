"""Phase 12 operator workflow with disposable, synthetic inputs only."""

import re
import subprocess

from playwright.sync_api import expect


def exercise(page, state, identity, mail, workspace):
    page.set_default_timeout(25000)

    def click(label, role="link"):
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
            lambda r: r.url.endswith("/reports/") and r.request.method == "POST"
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
