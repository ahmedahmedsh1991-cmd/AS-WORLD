#!/usr/bin/env python3
"""Browser-level regression checks for the Islamic section on its dedicated page."""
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
  errors=[];page.on("pageerror",lambda error:errors.append(str(error)))
  base=f"http://127.0.0.1:{server.server_address[1]}"
  page.goto(base+"/pages/category-religion.html",wait_until="domcontentloaded")
  frame=page.frame_locator("#section-app")
  panel=frame.locator("#categoryScreen.visible")
  panel.wait_for(timeout=15000)
  for title in ("القسم الشيعي","القسم السني","الرواديد والقصائد الحسينية","المصادر الإسلامية المشتركة"):
   if panel.get_by_text(title,exact=True).count()==0: raise AssertionError(f"Missing choice card: {title}")
  checks=[("القسم الشيعي","مكتب السيد علي السيستاني"),("القسم السني","ديوان الوقف السني"),("الرواديد والقصائد الحسينية","قصائد الشيخ حسين الأكرف"),("المصادر الإسلامية المشتركة","قراءة واستماع وتفسير")]
  for choice,expected in checks:
   panel.locator("a.religion-choice").filter(has_text=choice).click()
   if choice=="الرواديد والقصائد الحسينية": panel.locator('[data-roadeed-artist="akraf"]').click()
   panel.get_by_role("heading",name=expected).wait_for(state="visible",timeout=5000)
   panel.get_by_role("button",name="← رجوع إلى الأقسام").click()
   panel.get_by_role("heading",name="الدين والثقافة الإسلامية").wait_for(state="visible",timeout=5000)
  panel.get_by_role("button",name="← رجوع إلى الأقسام").click()
  page.wait_for_url("**/index.html",timeout=10000)
  if errors: raise AssertionError("Browser JavaScript errors: "+" | ".join(errors))
  browser.close()
 server.shutdown()
print("Islamic dedicated-page checks passed: hub, four choices, subpages and return.")
