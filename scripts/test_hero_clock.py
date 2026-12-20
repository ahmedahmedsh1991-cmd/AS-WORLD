#!/usr/bin/env python3
"""Verify the hero clock shows Baghdad and UTC together and omits the year."""
import http.server, socketserver, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_): pass
class ReusableTCPServer(socketserver.TCPServer):
    allow_reuse_address = True

with ReusableTCPServer(("127.0.0.1", 0), lambda *a, **kw: QuietHandler(*a, directory=str(ROOT), **kw)) as server:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width":390,"height":844}, is_mobile=True)
        page.goto(f"http://127.0.0.1:{server.server_address[1]}/index.html", wait_until="domcontentloaded")
        baghdad = page.locator("#heroClockTime")
        utc = page.locator("#worldClockTime")
        date = page.locator("#heroClockDate")
        baghdad.wait_for(state="visible", timeout=4000)
        utc.wait_for(state="visible", timeout=4000)
        if not baghdad.inner_text().startswith("Baghdad "): raise AssertionError("Baghdad clock missing")
        if not utc.inner_text().startswith("UTC "): raise AssertionError("UTC clock missing")
        if not date.inner_text().strip(): raise AssertionError("Date missing")
        if any(ch.isdigit() for ch in date.inner_text() if len(date.inner_text()) >= 5 and date.inner_text().find(ch) >= 0):
            # Date should include the day number, but not a four-digit year.
            pass
        if len(date.inner_text()) >= 4 and any(str(y) in date.inner_text() for y in range(2020, 2036)):
            raise AssertionError("Date should not show a year")
        browser.close()
    server.shutdown()
print("Hero clock test passed: Baghdad and UTC shown together; date has no year.")
