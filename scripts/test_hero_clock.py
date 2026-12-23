#!/usr/bin/env python3
"""Verify the hero clock shows Baghdad and UTC together in English without seconds."""
import http.server, socketserver, threading, re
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
        clock = page.locator("#heroClockTime")
        date = page.locator("#heroClockDate")
        clock.wait_for(state="visible", timeout=4000)
        text = clock.inner_text()
        if not text.startswith("Baghdad ") or "\\nUTC " not in text:
            raise AssertionError(f"Clock must show Baghdad and UTC together: {text!r}")
        if not re.fullmatch(r"Baghdad \\d{1,2}:\\d{2} [AP]M\\nUTC \\d{1,2}:\\d{2} [AP]M", text):
            raise AssertionError(f"Clock must use English 12-hour time without seconds: {text!r}")
        date_text = date.inner_text()
        if not re.fullmatch(r"\\d{2} / \\d{2}", date_text.strip()):
            raise AssertionError(f"Date must use DD / MM without year: {date_text!r}")
        if date.evaluate("(e) => getComputedStyle(e).fontSize") != clock.evaluate("(e) => getComputedStyle(e).fontSize"):
            raise AssertionError("Date and time must use the same font size")
        browser.close()
    server.shutdown()
print("Hero clock test passed: Baghdad and UTC together; English 12-hour time without seconds; date DD / MM.")
