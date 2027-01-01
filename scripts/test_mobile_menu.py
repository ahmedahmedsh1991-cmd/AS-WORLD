#!/usr/bin/env python3
"""Verify the mobile hamburger menu opens, navigates and closes."""
import http.server, socketserver, threading
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*_): pass
class ReusableTCPServer(socketserver.TCPServer):
    allow_reuse_address=True
with ReusableTCPServer(("127.0.0.1",0),lambda *a,**kw:QuietHandler(*a,directory=str(ROOT),**kw)) as server:
    threading.Thread(target=server.serve_forever,daemon=True).start()
    with sync_playwright() as p:
        browser=p.chromium.launch()
        page=browser.new_page(viewport={"width":390,"height":844},is_mobile=True)
        errors=[]
        page.on("pageerror",lambda error:errors.append(str(error)))
        page.goto(f"http://127.0.0.1:{server.server_address[1]}/index.html",wait_until="domcontentloaded")
        button=page.locator("#mobileMenuButton"); menu=page.locator("#siteMenu")
        button.wait_for(state="visible",timeout=5000); button.click()
        page.wait_for_function("document.querySelector('#siteMenu')?.classList.contains('open')")
        if not menu.is_visible(): raise AssertionError("Main menu is not visible after hamburger tap")
        if menu.locator("a").count()<10: raise AssertionError("Main menu links are missing")
        menu.locator('a[href="#sports-hub"]').click()
        page.wait_for_function("!document.querySelector('#siteMenu')?.classList.contains('open')")
        if button.get_attribute("aria-expanded")!="false": raise AssertionError("Menu did not close after navigation")
        if errors: raise AssertionError("Browser errors: "+str(errors))
        browser.close()
    server.shutdown()
print("Mobile main menu open, navigate and close test passed.")
