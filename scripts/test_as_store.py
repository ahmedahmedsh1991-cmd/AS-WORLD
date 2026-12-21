#!/usr/bin/env python3
"""Mobile regression test for AS STORE inside the real technology category screen."""
import http.server
import json
import socketserver
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = [{
    "id": "fixture-1",
    "title": "AS Test Game",
    "description": "Catalog fixture for store filtering",
    "category": "games",
    "version": "1.2.0",
    "compatibility": "Android 10+",
    "file_path": "packages/test/as-test-game.apk",
    "file_size_bytes": 2048,
    "sha256": "a" * 64
}]

class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass

class ReusableTCPServer(socketserver.TCPServer):
    allow_reuse_address = True

with ReusableTCPServer(("127.0.0.1", 0), lambda *a, **kw: QuietHandler(*a, directory=str(ROOT), **kw)) as server:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route("**/rest/v1/as_store_downloads**", lambda route: route.fulfill(
            status=200, content_type="application/json", body=json.dumps(FIXTURE)
        ))
        page.goto(f"http://127.0.0.1:{server.server_address[1]}/index.html", wait_until="domcontentloaded")

        # Wait for the catalog item before opening the category so the screen clone includes it.
        original_dynamic = page.locator("#asStoreGrid .as-store-download-card")
        original_dynamic.wait_for(state="attached", timeout=7000)
        if "AS Test Game" not in original_dynamic.inner_text():
            raise AssertionError("Published catalog item was not rendered")

        # Open the technology category as a visitor would; its contents are cloned into #categoryScreen.
        page.locator('#cards [data-cat="tech"] a[href="#tech-hub"]').click()
        screen = page.locator("#categoryScreen")
        screen.wait_for(state="visible", timeout=4000)

        store_grid = screen.locator('[data-clone-id="asStoreGrid"]')
        dynamic = store_grid.locator(".as-store-download-card")
        dynamic.wait_for(state="attached", timeout=4000)
        if "AS Test Game" not in dynamic.inner_text():
            raise AssertionError("The cloned AS STORE screen did not include the loaded catalog item")

        games_filter = screen.locator('[data-store-filter="games"]')
        if not games_filter.is_visible():
            raise AssertionError("Games filter is not visible inside the mobile category screen")
        games_filter.click()
        if dynamic.evaluate("(e) => e.hidden"):
            raise AssertionError("Dynamic game disappeared after selecting games filter")
        hidden_android = store_grid.locator('[data-store-category~="android"]')
        if hidden_android.count() and not hidden_android.first.evaluate("(e) => e.hidden"):
            raise AssertionError("Android-only item remained visible under games filter")

        search = screen.locator('[data-clone-id="asStoreSearch"]')
        search.fill("AS Test Game")
        if dynamic.evaluate("(e) => e.hidden"):
            raise AssertionError("Search hid the matching dynamic catalog item")
        visible = store_grid.locator('[data-store-category]:not([hidden])')
        if visible.count() != 1:
            raise AssertionError(f"Expected exactly one matching store card, found {visible.count()}")

        search.fill("no-such-store-item")
        if visible.count() != 0:
            raise AssertionError("Non-matching search should hide all store cards")
        if "ما لقينا نتائج" not in screen.locator('[data-clone-id="asStoreStatus"]').inner_text():
            raise AssertionError("Empty-search feedback is missing")

        if errors:
            raise AssertionError("JavaScript errors: " + " | ".join(errors))
        browser.close()
    server.shutdown()

print("AS STORE mobile test passed: real category navigation, cloned catalog, visible filters, search, and empty state.")
