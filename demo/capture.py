"""Exercise the demo in Chromium and refresh the five README screenshots."""

import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

output = Path(__file__).resolve().parents[1] / "docs" / "screenshots"
base = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8080").rstrip("/")
errors = []


def capture(page, name):
    page.mouse.move(1, 1)
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(700)
    assert not errors, errors
    page.screenshot(path=output / f"{name}.png")
    print("Captured", name)


def review(page):
    page.on(
        "console", lambda msg: errors.append(msg.text) if msg.type == "error" else None
    )
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto(base + "/login")
    page.get_by_text("Explore demo workspace").click()
    page.get_by_text("Incident trends").wait_for()
    page.get_by_text("Demo mode").wait_for()
    capture(page, "dashboard")
    page.get_by_role("link", name="Incidents", exact=True).click()
    title = page.get_by_text("Database connection pool exhausted").first
    title.wait_for()
    capture(page, "incidents")
    title.click()
    page.get_by_text("Start investigation").click()
    page.get_by_text("Verification", exact=True).first.wait_for()
    page.locator("#E1").wait_for()
    capture(page, "investigation")
    page.get_by_role("link", name="Postmortem").wait_for()
    page.get_by_role("link", name="Agent workflow").click()
    page.locator(".react-flow__node.complete").first.wait_for()
    capture(page, "agent-workflow")
    page.get_by_role("link", name="Postmortem").click()
    page.get_by_text("Download PDF").wait_for()
    capture(page, "postmortem")
    with page.expect_download() as downloaded:
        page.get_by_text("Download PDF").click()
    assert downloaded.value.suggested_filename.endswith(".pdf")
    response = page.request.get(downloaded.value.url)
    assert response.ok and response.body().startswith(b"%PDF")
    assert response.headers["content-type"] == "application/pdf"
    assert downloaded.value.path().read_bytes().startswith(b"%PDF")
    page.get_by_text("Save to knowledge base").click()
    page.get_by_text("Postmortem indexed in knowledge base").wait_for()
    page.get_by_role("link", name="Knowledge base", exact=True).click()
    page.get_by_text("Postmortem ·", exact=False).first.wait_for()
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(base + "/")
    page.get_by_text("Incident trends").wait_for()
    assert page.evaluate("document.body.scrollWidth") <= 390
    assert not errors, errors
    print("PDF response, indexing and mobile layout passed")


if __name__ == "__main__":
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=os.getenv("CHROMIUM_PATH"),
            args=os.getenv("CHROMIUM_ARGS", "").split(),
        )
        review(
            browser.new_page(
                accept_downloads=True,
                viewport={"width": 1440, "height": 900},
                timezone_id="UTC",
            )
        )
        browser.close()
