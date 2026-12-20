#!/usr/bin/env python3
"""Browser-level regression checks for the Islamic section navigation."""
import http.server
import socketserver
import subprocess
import threading
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]

class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass

class ReusableTCPServer(socketserver.TCPServer):
    allow_reuse_address = True

with ReusableTCPServer(("127.0.0.1", 0), lambda *a, **kw: QuietHandler(*a, directory=str(ROOT), **kw)) as server:
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_address[1]}/index.html"
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(url, wait_until="domcontentloaded")
        card = page.locator('#cards article.card[data-cat="religion"]')
        card.scroll_into_view_if_needed()
        card.locator("a").click()
        panel = page.locator("#religionDirectScreen")
        panel.wait_for(state="visible", timeout=5000)
        for title in ("القسم الشيعي", "القسم السني", "الرواديد والقصائد الحسينية", "المصادر الإسلامية المشتركة"):
            if panel.get_by_text(title, exact=True).count() == 0:
                raise AssertionError(f"Missing choice card: {title}")
        checks = [
            ("القسم الشيعي", "مكتب السيد علي السيستاني"),
            ("القسم السني", "ديوان الوقف السني"),
            ("الرواديد والقصائد الحسينية", "قصائد الشيخ حسين الأكرف"),
            ("المصادر الإسلامية المشتركة", "قراءة واستماع وتفسير"),
        ]
        for choice, expected in checks:
            panel.locator("a.religion-choice").filter(has_text=choice).click()
            if choice == "الرواديد والقصائد الحسينية":
                panel.locator('[data-roadeed-artist="akraf"]').click()
            panel.get_by_role("heading", name=expected).wait_for(state="visible", timeout=3000)
            panel.get_by_role("button", name="← رجوع إلى الأقسام").click()
            panel.wait_for(state="detached", timeout=3000)
            card.locator("a").click()
            panel.wait_for(state="visible", timeout=3000)
        if errors:
            raise AssertionError("Browser JavaScript errors: " + " | ".join(errors))
        browser.close()
    server.shutdown()
print("Islamic navigation browser checks passed: hub, three choices, each destination, and return.")
