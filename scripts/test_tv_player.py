#!/usr/bin/env python3
"""Verify the in-page live TV player switches between official channel destinations."""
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
        errors=[]
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"http://127.0.0.1:{server.server_address[1]}/index.html", wait_until="domcontentloaded")
        card=page.locator('#cards article.card[data-cat="news"]').first
        if card.count() == 0:
            card=page.locator('#cards article.card').filter(has_text="الأخبار").first
        card.scroll_into_view_if_needed()
        card.click(position={"x":35,"y":20})
        screen=page.locator("#categoryScreen")
        screen.wait_for(state="visible",timeout=4000)
        directory=screen.locator("#tvDirectory")
        directory.wait_for(state="attached",timeout=4000)
        cases=[
            ("alarabiya","UCahpxixMCwoANAftn6IxkTg"),
            ("aljazeera","UCfiwzLy-8yKzIbsmZTzxDgw"),
            ("iraqia","imn.iq"),
            ("sharqiya","alsharqiya.com"),
        ]
        for key, expected in cases:
            button=directory.locator(f'[data-tv="{key}"]')
            button.click()
            if key in ("alarabiya","aljazeera"):
                src=directory.locator("#tvPlayer").get_attribute("src") or ""
                if expected not in src: raise AssertionError(f"{key} player did not switch: {src}")
            else:
                href=directory.locator("#tvSelectedLink").get_attribute("href") or ""
                if expected not in href: raise AssertionError(f"{key} official link missing: {href}")
            if "active" not in (button.get_attribute("class") or ""):
                raise AssertionError(f"{key} was not marked active")
        if errors: raise AssertionError("JavaScript errors: "+" | ".join(errors))
        browser.close()
    server.shutdown()
print("Live TV mobile test passed: channel selection, embedded official feeds, and Iraqi channel links.")
