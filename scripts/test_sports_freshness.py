#!/usr/bin/env python3
"""Regression test for fresh/stale sports feed indicators on mobile."""
import http.server
import json
import socketserver
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = {
    "provider": "SportAPI",
    "timezone": "Asia/Baghdad",
    "updated_at": "2026-12-19T16:55:00+03:00",
    "last_error": None,
    "days": {"2026-12-19": [{
        "id": 1, "date": "2026-12-19", "kickoff_utc": "2026-12-19T14:00:00Z",
        "status": "Scheduled", "league": "Premier League",
        "home": "Test United", "away": "Test City",
        "home_score": None, "away_score": None
    }]}
}

class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass

class ReusableTCPServer(socketserver.TCPServer):
    allow_reuse_address = True

with ReusableTCPServer(("127.0.0.1", 0), lambda *a, **kw: QuietHandler(*a, directory=str(ROOT), **kw)) as server:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for now, expected_stale in [
            ("2026-12-19T17:00:00+03:00", False),
            ("2026-12-19T18:00:00+03:00", True),
        ]:
            page = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True)
            page.add_init_script(f"Date.now = () => new Date('{now}').getTime();")
            page.route("**/data/sports.json?*", lambda route: route.fulfill(
                status=200, content_type="application/json", body=json.dumps(FIXTURE)
            ))
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(f"http://127.0.0.1:{server.server_address[1]}/index.html", wait_until="domcontentloaded")
            sports_card = page.locator('#cards article.card[data-cat="sports"]')
            sports_card.scroll_into_view_if_needed()
            sports_card.click(position={"x": 40, "y": 20})
            screen = page.locator("#categoryScreen")
            screen.wait_for(state="visible", timeout=4000)
            page.locator("[data-open-sports-results]:visible").first.click()
            board = page.locator("[data-sports-board]:visible").first
            board.wait_for(state="visible", timeout=5000)
            stamp = board.locator("[data-sports-updated]")
            if expected_stale:
                if not stamp.evaluate("(el) => el.classList.contains('stale')"):
                    raise AssertionError("Stale feed did not receive warning styling")
                if "قد تكون البيانات متأخرة" not in stamp.inner_text():
                    raise AssertionError("Stale feed warning text is missing")
            else:
                if stamp.evaluate("(el) => el.classList.contains('stale')"):
                    raise AssertionError("Fresh feed was incorrectly marked stale")
                if "آخر تحديث" not in stamp.inner_text():
                    raise AssertionError("Fresh feed timestamp is missing")
            if errors:
                raise AssertionError("JavaScript errors: " + " | ".join(errors))
            page.close()
        browser.close()
    server.shutdown()

print("Sports freshness mobile test passed: fresh timestamp and stale warning.")
