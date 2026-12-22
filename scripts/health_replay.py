"""Disposable loopback health check. No internet request or router access."""

import json
import subprocess
from datetime import UTC, datetime

from playwright.sync_api import expect


def exercise(page, state):
    router = state / "router.json"
    router.write_text(
        json.dumps(
            dict(
                interface="lo",
                observed=datetime.now(UTC).isoformat(),
                devices=["Fixture device"],
            )
        )
    )
    router.chmod(0o600)
    sample = [
        "python",
        "-m",
        "python_agent.health",
        "--state",
        str(state),
        "--interface",
        "lo",
    ]
    subprocess.run(sample, check=True)
    page.get_by_role("link", name="Agents", exact=True).click()
    page.get_by_role("link", name="View health").click()
    page.get_by_text("No router export", exact=False).wait_for()
    app = state / "app.log"
    app.write_text("ERROR synthetic fixture message\n")
    subprocess.run(
        [*sample, "--router-export", str(router), "--app-log", str(app)], check=True
    )
    page.get_by_role("button", name="Refresh").click()
    expect(page.get_by_text("Fixture device", exact=True)).to_be_visible(timeout=20000)
    expect(page.locator("main")).to_contain_text("2 samples")
    expect(page.locator("main")).to_contain_text("Internet check · disabled")
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    page.set_viewport_size({"width": 1280, "height": 800})
    print(
        "PASS Linux health, sample refresh, router fixture, daily totals and mobile width"
    )
