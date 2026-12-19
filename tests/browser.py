"""Run against the seeded integration stack before replay tests."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

base = sys.argv[1]
output = Path("test-results")
output.mkdir(exist_ok=True)
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome")
    page = browser.new_page(viewport={"width": 1280, "height": 890}, locale="en-CA")
    page.set_default_timeout(8000)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(base)
    page.wait_for_selector("tbody tr")
    assert page.locator("tbody tr").count() == 6
    assert "5,729.11" in page.locator("#metrics").inner_text()
    page.screenshot(path=output / "review.png", full_page=True)
    page.get_by_role("button", name="Review", exact=True).click()
    assert page.locator("tbody tr").count() == 3
    page.locator("input").fill("1045")
    assert "0.01" in page.locator("aside").inner_text()
    page.locator("input").fill("")
    page.get_by_role("button", name="Matched", exact=True).click()
    assert page.locator("tbody tr").count() == 3
    page.set_viewport_size({"width": 375, "height": 800})
    assert page.evaluate("document.documentElement.scrollWidth") <= 375
    page.route("**/api/invoices", lambda route: route.fulfill(status=503))
    page.locator("#refresh").click()
    page.wait_for_selector('#state:text("Data unavailable")')
    assert page.locator("tbody tr").count() == 0
    assert page.locator("input").is_disabled()
    assert not page.locator("#metrics").inner_text()
    page.unroute("**/api/invoices")
    page.locator("#refresh").click()
    page.wait_for_selector("tbody tr")
    assert page.locator("input").is_enabled()
    assert page.locator("tbody tr").count() == 3
    assert not errors, errors
    browser.close()
    print("PASS browser totals, filters, penny exception, mobile width and outage")
