#!/usr/bin/env python3
"""Verify the hero clock alternates between Baghdad and UTC and formats date DD / MM / YYYY."""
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
        clock = page.locator("#heroClockTime")
        date = page.locator("#heroClockDate")
        clock.wait_for(state="visible", timeout=4000)
        first = clock.inner_text()
        if not (first.startswith("Baghdad ") or first.startswith("UTC ")):
            raise AssertionError("Clock must show Baghdad or UTC")
        page.wait_for_function("() => { const e=document.querySelector('#heroClockTime'); return e && e.textContent.startsWith('UTC '); }", timeout=8000) if first.startswith("Baghdad ") else page.wait_for_function("() => { const e=document.querySelector('#heroClockTime'); return e && e.textContent.startsWith('Baghdad '); }", timeout=8000)
        second = clock.inner_text()
        if second[:4] == first[:4]: raise AssertionError("Clock did not alternate time zones")
        date_text = date.inner_text()
        if not date_text.strip(): raise AssertionError("Date missing")
        import re
        if not re.fullmatch(r"\d{2} / \d{2} / \d{4}", date_text.strip()):
            raise AssertionError(f"Date must use DD / MM / YYYY, got: {date_text!r}")
        if date.evaluate("(e) => getComputedStyle(e).fontSize") != clock.evaluate("(e) => getComputedStyle(e).fontSize"):
            raise AssertionError("Date and time must use the same font size")
        browser.close()
    server.shutdown()
print("Hero clock test passed: Baghdad and UTC alternate; date is DD / MM / YYYY at matching size.")
