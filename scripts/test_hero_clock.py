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
        text = clock.text_content().strip()
        if not re.fullmatch(r"Baghdad \d{1,2}:\d{2} [AP]M", text):
            raise AssertionError(f"Clock must initially show Baghdad in English 12-hour time without seconds: {text!r}")
        date_text = date.inner_text()
        if not re.fullmatch(r"\d{2} / \d{2}", date_text.strip()):
            raise AssertionError(f"Date must show DD / MM only, without year: {date_text!r}")
        page.wait_for_function(
            "() => /^UTC \\d{1,2}:\\d{2} [AP]M$/.test(document.querySelector('#heroClockTime')?.textContent.trim() || '')",
            timeout=7000
        )
        utc_text = clock.text_content().strip()
        if not re.fullmatch(r"UTC \d{1,2}:\d{2} [AP]M", utc_text):
            raise AssertionError(f"Clock did not rotate to UTC after five seconds: {utc_text!r}")
        if date.evaluate("(e) => getComputedStyle(e).fontSize") != clock.evaluate("(e) => getComputedStyle(e).fontSize"):
            raise AssertionError("Date and time must use the same font size")
        # Mock current weather so the test is deterministic and does not depend on an external service.
        page.route("https://api.open-meteo.com/v1/forecast**", lambda route: route.fulfill(
            status=200,
            content_type="application/json",
            body='{"current":{"temperature_2m":24.4,"weather_code":0,"is_day":1}}'
        ))
        page.reload(wait_until="domcontentloaded")
        weather = page.locator("#heroWeather")
        page.wait_for_function("document.querySelector('#heroWeatherTemp')?.textContent === '24°C'", timeout=4000)
        if page.locator("#heroWeatherIcon").inner_text() != "☀️":
            raise AssertionError("Sunny weather code must display a sun icon")
        if page.locator("#heroWeatherLabel").inner_text() != "صحو":
            raise AssertionError("Sunny weather code must display the Arabic condition")
        if "24 درجة مئوية" not in weather.get_attribute("aria-label"):
            raise AssertionError("Weather accessibility label must include the current temperature")
        browser.close()
    server.shutdown()
print("Hero clock and Baghdad live weather tests passed: Baghdad and UTC together; date DD / MM; weather icon, condition and temperature.")
