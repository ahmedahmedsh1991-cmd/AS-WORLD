#!/usr/bin/env python3
"""Mobile regression test for opening and using the currency converter from navigation."""
import http.server
import json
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

        page.route("https://iraqsm.com/data/fx.json**", lambda route: route.fulfill(
            status=200, content_type="application/json",
            body=json.dumps({"data": {
                "parallel": {"buy": 1500, "sell": 1510, "publishedAt": "2026-12-24T09:00:00+03:00"},
                "official": {"cbi": 1310}
            }, "asOf": "2026-12-24"})
        ))
        page.route("https://open.er-api.com/v6/latest/USD", lambda route: route.fulfill(
            status=200, content_type="application/json",
            body=json.dumps({"result": "success", "rates": {"USD": 1, "IQD": 1310, "EUR": 0.9, "GBP": 0.8, "TRY": 30}})
        ))
        page.route("https://api.gold-api.com/price/XAU", lambda route: route.fulfill(
            status=200, content_type="application/json", body='{"price":4300}'
        ))

        page.goto(f"http://127.0.0.1:{server.server_address[1]}/index.html", wait_until="domcontentloaded")
        menu_button = page.locator("#mobileMenuButton")
        menu_button.click()
        menu_link = page.locator("#siteMenu a").filter(has_text="محول العملات")
        menu_link.click()

        screen = page.locator("#categoryScreen.visible")
        screen.wait_for(state="visible", timeout=5000)
        converter = screen.locator('[data-clone-id="asCurrencyConverter"]')
        converter.wait_for(state="visible", timeout=5000)
        amount = converter.locator('[data-clone-id="asCurrencyAmount"]')
        amount.wait_for(state="visible", timeout=5000)
        page.wait_for_function("document.activeElement?.getAttribute('data-clone-id') === 'asCurrencyAmount'", timeout=5000)

        amount.fill("2")
        converter.locator('[data-clone-id="asCurrencyCode"]').select_option("EUR")
        result = converter.locator('[data-clone-id="asCurrencyResult"]')
        page.wait_for_function("document.querySelector('[data-clone-id=\"asCurrencyResult\"]')?.textContent.includes('3,356')", timeout=5000)
        if "3,356" not in result.inner_text():
            raise AssertionError("EUR conversion did not use the mocked Baghdad sell rate: " + result.inner_text())
        if errors:
            raise AssertionError("JavaScript errors: " + " | ".join(errors))
        browser.close()
    server.shutdown()

print("Currency converter mobile test passed: menu navigation, focus, currency selection and IQD calculation.")
