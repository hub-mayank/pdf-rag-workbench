"""End-to-end checks and real screenshots in a fresh Chromium context."""

import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8391"
out = Path("docs/screenshots")
with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    context = browser.new_context(viewport={"width": 1440, "height": 960})
    page = context.new_page()
    page.set_default_timeout(65000)
    page.on("pageerror", lambda error: print("error", error, flush=True))
    page.on(
        "response",
        lambda r: print(r.status, r.url, flush=True) if r.status >= 400 else None,
    )
    page.on("dialog", lambda d: d.accept())

    def click(t):
        page.get_by_role("button", name=t, exact=True).first.click()

    def widths():
        for w, h in [(390, 844), (800, 1024), (1440, 960)]:
            page.set_viewport_size({"width": w, "height": h})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), w

    def shot(name):
        page.evaluate("document.fonts.ready")
        page.screenshot(path=out / (name + ".png"))

    page.goto(base, wait_until="networkidle")
    widths()
    shot("upload")
    click("Try sample document →")
    expect(page.locator("#metadata")).to_contain_text("MiniLM", timeout=65000)
    page.locator("#page").evaluate("(e)=>e.decode()") if page.locator(
        "#page"
    ).get_attribute("src") else page.wait_for_selector("#page[src]")
    widths()
    shot("overview")
    click("Ask")
    click("What is the application deadline?")
    expect(page.locator(".answer p")).to_contain_text("12 January 2027", timeout=30000)
    page.locator(".answer .ref").click()
    expect(page.locator("#quote")).to_contain_text("12 January")
    page.wait_for_selector("#page[src]")
    page.locator("#page").evaluate("(e)=>e.decode()")
    shot("evidence")
    page.locator("#ask input").fill("Is accommodation provided?")
    page.locator("#ask button").click()
    expect(page.locator(".answer p").last).to_have_text(
        "Not specified in the document", timeout=20000
    )
    click("Eligibility")
    for key, v in [("CGPA", "7.8"), ("Branch", "IT"), ("Active backlogs", "1")]:
        page.locator('[name="' + key + '"]').fill(v)
    click("Compare requirements")
    expect(page.locator("#verdict")).to_contain_text("Does not meet requirement")
    expect(page.locator("#verdict")).to_contain_text("Meets requirement")
    widths()
    click("Checklist")
    page.locator(".task input").first.check()
    page.wait_for_timeout(600)
    page.reload(wait_until="networkidle")
    click("Checklist")
    expect(page.locator(".task input").first).to_be_checked()
    click("Retrieval")
    expect(page.locator("#panel")).to_contain_text("accommodation")
    fresh = page.context.new_page()
    fresh.goto(base, wait_until="networkidle")
    expect(fresh.locator("#start")).to_be_visible()
    fresh.close()
    click("Delete document")
    page.wait_for_selector("#start:visible")
    page.wait_for_load_state("networkidle")
    page.locator("#file").set_input_files("documents/sample.pdf")
    expect(page.locator("#metadata")).to_contain_text("3 pages", timeout=15000)
    click("Ask")
    page.locator("#ask input").fill("What is machine learning?")
    page.locator("#ask button").click()
    expect(page.locator(".answer p")).to_contain_text("Machine learning", timeout=15000)
    print("uploaded answer", page.locator(".answer p").inner_text())
    click("Delete document")
    page.wait_for_selector("#start:visible")
    page.wait_for_load_state("networkidle")
    print("PASS", base)
    browser.close()
