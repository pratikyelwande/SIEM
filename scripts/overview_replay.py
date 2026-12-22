"""Browser regression for an isolated fixture workspace in smoke_replay."""

from playwright.sync_api import expect


def exercise(page):
    def button(name):
        return page.get_by_role("button", name=name, exact=True)

    def visit(label):
        page.get_by_role("navigation").get_by_role(
            "link", name=label, exact=True
        ).click()

    def fits():
        assert page.evaluate(
            "document.documentElement.scrollWidth <= window.innerWidth"
        )

    visit("Overview")
    page.get_by_text("Includes fixture data", exact=False).wait_for()
    fits()
    button("Collapse navigation").click()
    button("Expand navigation").click()
    page.get_by_label("Time range").select_option("week")
    bins = page.get_by_role("group", name="Activity by UTC interval").get_by_role(
        "button"
    )
    expect(bins).to_have_count(7, timeout=20000)
    bins.last.focus()
    page.keyboard.press("Home")
    expect(bins.first).to_be_focused()
    page.keyboard.press("ArrowRight")
    expect(bins.nth(1)).to_be_focused()
    button("Alerts").click()
    expect(button("Alerts")).to_have_attribute("aria-pressed", "true")
    button("Events").click()

    # A failed refresh must never leave apparently current counters on screen.
    pattern = "**/overview/?period=*"
    page.route(
        pattern,
        lambda route: route.fulfill(status=503, json={"detail": "Fixture outage"}),
    )
    button("Refresh overview").click()
    page.get_by_text("Fixture outage", exact=False).wait_for()
    expect(page.get_by_text("Events received", exact=True)).to_have_count(0)
    page.unroute(pattern)
    button("Retry").click()
    page.get_by_text("Events received", exact=True).wait_for()
    expect(page.get_by_label("Time range")).to_have_value("week")

    page.keyboard.press("Control+k")
    search = page.get_by_role("dialog").get_by_role("combobox")
    search.fill("settings")
    page.keyboard.press("Enter")
    page.get_by_role("heading", name="Audit history").wait_for()
    page.get_by_text("records · Page", exact=False).wait_for()
    reduce = page.get_by_label("Reduce motion on this browser")
    reduce.check()
    page.reload()
    expect(reduce).to_be_checked(timeout=30000)
    assert (
        page.locator(".page-entry").evaluate("el=>getComputedStyle(el).animationName")
        == "none"
    )
    reduce.uncheck()
    page.emulate_media(reduced_motion="reduce")
    page.set_viewport_size({"width": 390, "height": 844})
    fits()
    button("Open navigation").click()
    page.keyboard.press("Escape")
    expect(button("Open navigation")).to_be_focused()
    button("Open navigation").click()
    visit("Overview")
    page.get_by_text("Events received", exact=True).wait_for()
    fits()
    assert (
        page.locator(".bar").first.evaluate("el=>getComputedStyle(el).animationName")
        == "none"
    )
    page.set_viewport_size({"width": 1280, "height": 800})
    page.emulate_media(reduced_motion="no-preference")
    print(
        "PASS overview, time ranges, keyboard, outage recovery, admin audit, mobile and reduced motion"
    )
