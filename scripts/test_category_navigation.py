#!/usr/bin/env python3
"""Smoke-test every homepage category card on a mobile-sized browser."""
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
        cards=page.locator('#cards article.card[data-cat]:not([data-cat="religion"])')
        total=cards.count()
        if total < 10: raise AssertionError(f"Expected many homepage categories, found {total}")
        for index in range(total):
            card=cards.nth(index)
            key=card.get_attribute("data-cat")
            card.scroll_into_view_if_needed()
            card.click(position={"x": min(40, max(5, card.bounding_box()["width"]-5)), "y": 20})
            screen=page.locator("#categoryScreen")
            try:
                screen.wait_for(state="visible", timeout=4000)
            except Exception as error:
                href = card.locator("a").first.get_attribute("href") if card.locator("a").count() else "no-link"
                raise AssertionError(f"Category {key} did not open (target={href}): {error}; page errors={errors}")
            title=screen.locator(".category-screen-title")
            top_button=screen.locator(".category-top-button[aria-label=\"العودة إلى أعلى القسم\"]")
            if top_button.count() != 1:
                raise AssertionError(f"Category {key} is missing the mobile back-to-top control")
            if not title.inner_text().strip():
                raise AssertionError(f"Category {key} opened without a title")
            screen.get_by_role("button", name="← رجوع إلى الأقسام").click()
            screen.wait_for(state="hidden", timeout=3000)
        if errors: raise AssertionError("JavaScript errors: "+" | ".join(errors))
        browser.close()
    server.shutdown()
print(f"Mobile category smoke test passed: {total} category cards opened and returned.")
