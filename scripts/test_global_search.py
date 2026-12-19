#!/usr/bin/env python3
"""Mobile smoke tests for the homepage's cross-section search."""
import http.server
import socketserver
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]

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
        page.goto(f"http://127.0.0.1:{server.server_address[1]}/index.html", wait_until="domcontentloaded")

        search = page.locator("#searchInput")
        panel = page.locator("#globalSearchResults")
        search.fill("الخصم")
        panel.wait_for(state="visible", timeout=5000)
        results = panel.locator(".global-search-result")
        if results.count() < 1:
            raise AssertionError("Global search did not find the known discount/calculator content")
        if "نتائج البحث" not in panel.inner_text():
            raise AssertionError("Global search results heading is missing")

        first = results.first
        first.click()
        page.locator("#categoryScreen.visible").wait_for(state="visible", timeout=4000)
        page.get_by_role("button", name="← رجوع إلى الأقسام").click()
        page.locator("#categoryScreen.visible").wait_for(state="hidden", timeout=3000)

        # Arabic letter normalization should still produce matching results.
        search.fill("الحاسبات")
        panel.wait_for(state="visible", timeout=3000)
        if panel.locator(".global-search-result").count() < 1:
            raise AssertionError("Arabic search normalization returned no calculator results")

        if errors:
            raise AssertionError("JavaScript errors: " + " | ".join(errors))
        browser.close()
    server.shutdown()

print("Global search mobile smoke test passed: cross-section results, open/back navigation, and Arabic search.")
