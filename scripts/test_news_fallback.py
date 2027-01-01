#!/usr/bin/env python3
"""Verify the latest-headlines panel falls back to the cached feed when RSS proxy requests fail."""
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
        page.route("**/api.rss2json.com/**", lambda route: route.fulfill(
            status=503, content_type="application/json", body='{"status":"error"}'
        ))
        page.goto(f"http://127.0.0.1:{server.server_address[1]}/index.html", wait_until="domcontentloaded")
        status = page.locator("#newsStatus")
        status.wait_for(state="attached", timeout=5000)
        page.wait_for_function(
            "() => document.querySelector('#newsStatus')?.textContent.includes('آخر الأخبار المحفوظة')",
            timeout=8000
        )
        cards = page.locator("#newsFeedList .news-item")
        if cards.count() == 0:
            raise AssertionError("Cached news fallback did not render any headlines")
        link = cards.first.locator("a")
        if not (link.get_attribute("href") or "").startswith("https://"):
            raise AssertionError("Cached headline does not link to its HTTPS publisher URL")
        if errors:
            raise AssertionError("JavaScript errors: " + " | ".join(errors))
        browser.close()
    server.shutdown()

print("News fallback test passed: failed live RSS proxy requests correctly render cached headlines.")
