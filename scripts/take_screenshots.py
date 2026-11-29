"""Capture the README screenshots from the running fixtures.

Needs the fixtures running (``python scripts/serve_fixtures.py --background``)
and a security-suite report in ``evidence/security`` (run the suite first).
Requires Playwright: ``pip install playwright && playwright install chromium``.

Writes three images to ``docs/images``:

* ``storefront.png``          the Azam Trading Store home page
* ``auth-log-xss-fixed.png``  the SecurePortal auth log showing an HTML
                              payload rendered as plain text (finding F-01)
* ``security-report.png``     the summary of the security-suite report

The ``screenshots`` workflow runs this script and commits the images, so they
always reflect the current code.
"""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "images"
STORE_URL = "http://127.0.0.1:8001/"
PORTAL_URL = "http://127.0.0.1:8002/"
REPORT = ROOT / "evidence" / "security" / "report.html"
XSS_PAYLOAD = "<img src=x data-probe=1 alt=xss-probe>"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    if not REPORT.exists():
        raise SystemExit(f"Run the security suite first; {REPORT} not found.")

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 760})

        page.goto(STORE_URL, wait_until="networkidle")
        page.screenshot(path=OUT / "storefront.png")

        # Plant the payload as an anonymous visitor, then view it as admin.
        page.request.post(f"{PORTAL_URL}api/login", data={"username": XSS_PAYLOAD, "password": "x"})
        page.set_viewport_size({"width": 1280, "height": 900})
        page.goto(PORTAL_URL, wait_until="networkidle")
        page.fill("#username", "qa_admin")
        page.fill("#password", "LocalOnly!234")
        page.click("#signin")
        page.wait_for_url("**/dashboard")
        page.click("#refresh-log")
        page.wait_for_selector("#log-body >> text=xss-probe")
        if page.locator("#log-body img[data-probe]").count():
            raise SystemExit("Payload was rendered as HTML; refusing to publish the screenshot.")
        page.locator("section:has(#refresh-log), .card:has(#refresh-log)").last.screenshot(
            path=OUT / "auth-log-xss-fixed.png"
        )

        page.set_viewport_size({"width": 870, "height": 340})
        page.goto(REPORT.as_uri(), wait_until="load")
        page.wait_for_timeout(1500)
        page.screenshot(path=OUT / "security-report.png")

        browser.close()

    for image in sorted(OUT.glob("*.png")):
        print(f"wrote {image.relative_to(ROOT)} ({image.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
