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
        page.evaluate("openCategory('latest-news','آخر الأخبار')")
        screen=page.locator("#categoryScreen")
        screen.wait_for(state="visible",timeout=4000)
        directory=screen.locator('[data-clone-id="tvDirectory"]')
        directory.wait_for(state="attached",timeout=4000)
        cases=[
            ("aljazeera","UCfiwzLy-8yKzIbsmZTzxDgw"),
            ("alarabiya","UCahpxixMCwoANAftn6IxkTg"),
            ("alhadath","UCrj5BGAhtWxDfqbza9T9hqA"),
            ("skynews","UCIJXOvggjKtCagMfxvcCzAA"),
            ("bbcArabic","UCelk6aHijZq-GJBBB9YpReA"),
            ("dwArabic","UC30ditU5JI16o5NbFsHde_Q"),
            ("iraqia","UC36FeAef1hBngAO9gvXiNLw"),
            ("sharqiya","UC4wI0bNpRBauwbKgRaQyTVQ"),
            ("sharqiyaNews","UC4wI0bNpRBauwbKgRaQyTVQ"),
        ]
        player=directory.locator('[data-clone-id="tvPlayer"]')
        for key, expected in cases:
            button=directory.locator('[data-tv="'+key+'"]')
            button.click()
            src=player.get_attribute("src") or ""
            if expected not in src: raise AssertionError(key+" player did not switch: "+src)
            for param in ("autoplay=1","mute=0","controls=1","playsinline=1"):
                if param not in src: raise AssertionError(key+" missing "+param)
            if "active" not in (button.get_attribute("class") or ""):
                raise AssertionError(key+" was not marked active")
            if button.get_attribute("aria-pressed") != "true":
                raise AssertionError(key+" was not announced as selected")
        columns=directory.locator(".tv-channel-list").evaluate("(el) => getComputedStyle(el).gridTemplateColumns.split(' ').length")
        if columns < 2: raise AssertionError("TV remote should show two channel columns on mobile")
        if player.evaluate("el => el.getBoundingClientRect().top") >= directory.locator('[data-tv="aljazeera"]').evaluate("el => el.getBoundingClientRect().top"):
            raise AssertionError("TV player must appear above the channel buttons")
        if directory.locator(".tv-open, .tv-channel-list a").count():
            raise AssertionError("TV channel controls must not redirect to external links")
        if errors: raise AssertionError("JavaScript errors: "+" | ".join(errors))
        browser.close()
    server.shutdown()
print("Live TV mobile test passed: channel selection, embedded official feeds, and Iraqi channel links.")
