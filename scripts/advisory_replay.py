"""Advisory UI regression for the disposable browser harness. Synthetic metadata only."""

import json
import subprocess

from playwright.sync_api import expect


def exercise(page, state, identity, mail, workspace):
    manage = ["python", "services/django/manage.py"]
    item = "CVE-2099-987654"
    stamp = "2025-01-02T12:00:00Z"
    sample = state / "review.json"

    def run(doc, *args):
        sample.write_text(json.dumps(doc))
        subprocess.run([*manage, *args, "--file", str(sample)], check=True)

    cna = dict(
        descriptions=[dict(lang="en", value="Synthetic advisory fixture")],
        metrics=[dict(cvssV3_1=dict(baseScore=7.1))],
    )
    run(
        dict(
            cveMetadata=dict(cveId=item, state="PUBLISHED", dateUpdated=stamp),
            containers=dict(cna=cna),
        ),
        "sync_advisories",
        "--source",
        "cve",
    )
    run(
        dict(
            id="FIXTURE-123",
            aliases=[item],
            summary="Synthetic OSV fixture",
            modified=stamp,
        ),
        "sync_advisories",
        "--source",
        "osv",
    )
    page.get_by_role("link", name="Advisories", exact=True).click()
    page.get_by_text("0 eligible examples", exact=True).wait_for()
    workspace_id = page.get_by_label("Workspace", exact=True).input_value()
    page.get_by_label("Search advisories").fill(item)
    page.get_by_label("Severity", exact=True).select_option("high")
    page.get_by_role("button", name="Search", exact=True).click()
    page.get_by_role("button", name=item).click()
    page.get_by_text("No matching review.", exact=False).wait_for()
    row = dict(
        cve=item,
        package="example-fixture",
        installed="1.0.7",
        fixed="1.0.8",
        status="affected",
        reference="TEST-123",
    )
    run(
        dict(
            agent_id=identity,
            observed=stamp,
            inventory={"example-fixture": "1.0.7"},
            assessments=[row],
        ),
        "import_vendor_review",
        "--workspace-id",
        workspace_id,
    )
    page.get_by_role("button", name="Refresh").click()
    page.get_by_text("example-fixture 1.0.7", exact=True).wait_for()
    expect(page.locator("main")).to_contain_text("Fixed version 1.0.8")
    expect(page.locator("main")).to_contain_text(identity)
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    page.set_viewport_size({"width": 1280, "height": 800})
    subprocess.run([*manage, "grant_access", mail, workspace, "analyst"], check=True)
    page.reload()
    page.get_by_label("Package status").select_option("affected")
    page.get_by_role("button", name="Search", exact=True).click()
    page.get_by_role("button", name=item).click()
    page.get_by_text("Device and installed version hidden", exact=False).wait_for()
    expect(page.locator("main")).not_to_contain_text(identity)
    expect(page.locator("main")).not_to_contain_text("1.0.7")
    print(
        "PASS advisory citations, review import, unknown exposure, role masking, filters, readiness and mobile width"
    )
