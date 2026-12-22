#!/usr/bin/env python3
"""Browser regression checks for the Islamic hub and its four paths on the standalone page."""
import http.server,socketserver,threading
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
  checks=[("القسم الشيعي","مكتب السيد علي السيستاني"),("القسم السني","ديوان الوقف السني"),("الرواديد والقصائد الحسينية","قصائد الشيخ حسين الأكرف"),("المصادر الإسلامية المشتركة","قراءة واستماع وتفسير")]
  for choice,expected in checks:
   page.goto(base+"/pages/category-religion.html",wait_until="domcontentloaded")
   panel=page.locator("#categoryScreen.visible")
   panel.wait_for(timeout=20000)
   choice_link=panel.locator("a.religion-choice").filter(has_text=choice)
   if not choice_link.is_visible():
    details=choice_link.evaluate("(el)=>{const a=[];for(let n=el;n&&a.length<6;n=n.parentElement){const c=getComputedStyle(n);a.push({tag:n.tagName,id:n.id,cls:n.className,display:c.display,visibility:c.visibility,opacity:c.opacity,rect:n.getBoundingClientRect().toJSON()})}return a}")
    raise AssertionError(f"Islamic path not visible: {details}")
   choice_link.click()
   if choice=="الرواديد والقصائد الحسينية":
    panel.locator('[data-roadeed-artist="akraf"]').click()
   panel.get_by_role("heading",name=expected).wait_for(state="visible",timeout=7000)
   panel.get_by_role("button",name="← العودة إلى الصفحة الرئيسية").click()
   page.wait_for_url("**/index.html",timeout=10000)
  if errors: raise AssertionError("Browser JavaScript errors: "+" | ".join(errors))
  browser.close()
 server.shutdown()
print("Islamic standalone-page checks passed: four paths and homepage return.")
