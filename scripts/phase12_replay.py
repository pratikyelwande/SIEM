"""Phase 12 operator workflow with disposable, synthetic inputs only."""

import re
import subprocess

from playwright.sync_api import expect


def exercise(page, state, identity, mail, workspace):
    page.set_default_timeout(25000)

    def click(label, role="link"):
        page.get_by_role(role, name=label, exact=True).click()

    def seen(label):
        page.get_by_text(label, exact=True).first.wait_for()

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
