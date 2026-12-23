"""Opt-in read-only comparison on the enrolled Linux SIEM host. No egress."""

import json
import os
import shutil
import subprocess
from ipaddress import ip_interface
from pathlib import Path
from uuid import UUID

from playwright.sync_api import sync_playwright


def read(*args):
    return subprocess.check_output(args, timeout=5, text=True).strip()


def verify(page, name, host):
    def query(*args):
        return json.loads(read("/usr/sbin/ip", "-j", *args, "dev", name))

    (link,) = query("address", "show")
    addresses = {
        str(ip_interface(f"{a['local']}/{a['prefixlen']}")): a["scope"]
        for a in link["addr_info"]
        if a["family"] in {"inet", "inet6"}
    }
    gateways = {
        r["gateway"]
        for family in ("-4", "-6")
        for r in query(family, "route", "show", "default")
        if r.get("gateway")
    }
    ref = read("/usr/bin/nmcli", "-g", "GENERAL.CON-UUID", "device", "show", name)
    v4, v6 = ("unknown", "unknown")
    if ref and ref != "--":
        v4, v6 = read(
            "/usr/bin/nmcli",
            "-g",
            "ipv4.method,ipv6.method",
            "connection",
            "show",
            "uuid",
            str(UUID(ref)),
        ).splitlines()
    methods = {"manual": "Static", "disabled": "Disabled"}
    page.get_by_text("Current MAC", exact=True).wait_for()
    selector = page.get_by_label("Identity interface")
    opts = selector.locator("option").evaluate_all(
        "opts=>opts.map(o=>[o.textContent,o.value])"
    )
    chosen = next(v for text, v in opts if " · " + name + " · Linux" in text)
    selector.select_option(chosen)
    page.get_by_text("MAC history, IPv6 and public addresses", exact=True).click()
    page.get_by_text("Permanent MAC · OS", exact=True).wait_for()
    values = page.locator(".host-identity").evaluate(
        "el=>Object.fromEntries([...el.querySelectorAll('dt')].map(t=>[t.textContent,t.nextElementSibling.textContent]))"
    )
    assert values["Interface"] == name
    assert values["Current MAC"] == link["address"]
    assert values["Permanent MAC · OS"] == link.get("permaddr", "Unknown")
    assert values["IPv4 profile"] == {**methods, "auto": "DHCP"}.get(v4, "Unknown")
    assert values["IPv6 profile"] == {**methods, "dhcp": "DHCP"}.get(v6, "Unknown")
    assert values["Default gateways"] == (
        ", ".join(sorted(gateways)) or "None observed"
    )
    for family in (4, 6):
        expected = ", ".join(
            f"{a} · {addresses[a]}"
            for a in sorted(addresses)
            if ip_interface(a).version == family
        )
        assert values[f"Assigned IPv{family}"] == (expected or "None observed")
        assert values[f"Public egress IPv{family}"].startswith("Disabled")
    assert "Link " + link["operstate"].lower() in page.locator("main").inner_text()
    assert page.request.get("/api/v1/agents/host/").json()["agent"]["id"] == str(host)
    for width in [360, 1360]:
        page.set_viewport_size({"width": width, "height": 844})
        assert page.evaluate(
            "document.documentElement.scrollWidth <= window.innerWidth"
        )
    print(
        "PASS enrolled UUID, local link, OS MAC fields, profile methods, prefixes, scope, gateways, disabled egress and layout"
    )


if __name__ == "__main__":
    if os.getenv("SIEM_VERIFY_HOST") != "yes":
        raise SystemExit("Requires explicit local host comparison opt-in.")
    path = Path(os.environ["SIEM_TEST_LOGIN"])
    if path.stat().st_uid != os.getuid() or path.stat().st_mode & 0o077:
        raise SystemExit("Use an owner-only test login file.")
    login = dict(line.split(": ", 1) for line in path.read_text().splitlines())
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        page = browser.new_page(
            base_url=f"http://127.0.0.1:{int(os.environ['SIEM_UI_PORT'])}"
        )
        page.goto("/host")
        for label in ["Email", "Password"]:
            page.get_by_label(label, exact=True).fill(login[label])
        page.get_by_role("button", name="Sign in", exact=True).click()
        verify(page, os.environ["IFACE"], UUID(os.environ["SIEM_HOST_AGENT_ID"]))
        page.get_by_role("button", name="Sign out").click()
        page.get_by_role("button", name="Sign in", exact=True).wait_for()
        browser.close()
