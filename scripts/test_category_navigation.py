#!/usr/bin/env python3
"""Mobile smoke-test for all dedicated AS WORLD category pages."""
import http.server, socketserver, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
CATEGORIES = {
 "news":"category-news.html","jobs":"category-jobs.html","ai":"category-ai.html",
 "tech":"category-tech.html","learn":"category-learning.html","sports":"category-sports.html",
 "business":"category-business.html","tools":"category-tools.html","health":"category-health.html",
 "religion":"category-religion.html","fun":"category-entertainment.html","travel":"category-travel.html",
 "shopping":"category-shopping.html","cars":"category-cars.html","food":"category-food.html",
 "music":"category-music.html","design":"category-design.html","language":"category-language.html",
 "places":"category-places.html"
}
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
  base=f"http://127.0.0.1:{server.server_address[1]}"
  page.goto(base+"/index.html",wait_until="domcontentloaded")
  cards=page.locator('#cards article.card[data-cat]')
  if cards.count()!=len(CATEGORIES): raise AssertionError(f"Expected {len(CATEGORIES)} category cards, found {cards.count()}")
  for key,slug in CATEGORIES.items():
   card=page.locator(f'#cards article.card[data-cat="{key}"]')
   if card.count()!=1: raise AssertionError(f"Missing homepage card: {key}")
   href=card.locator("a[href]").get_attribute("href")
   if not href or not href.endswith(slug): raise AssertionError(f"Wrong destination for {key}: {href}")
   destination=(ROOT / href).resolve()
   if not destination.is_file(): raise AssertionError(f"Missing category page file for {key}: {destination}")
   page.goto(base+"/"+href,wait_until="domcontentloaded")
   page.wait_for_url("**/pages/"+slug,timeout=10000)
   frame=page.frame_locator("#section-app")
   if key=="religion":
    panel=frame.locator("#religionDirectScreen")
    panel.wait_for(timeout=15000)
    if panel.locator("a.religion-choice").count()!=4: raise AssertionError("Islamic hub must show four clear paths")
    panel.locator("button").filter(has_text="رجوع إلى الأقسام").click()
   else:
    panel=frame.locator("#categoryScreen.visible")
    panel.wait_for(timeout=15000)
    title=panel.locator(".category-screen-title")
    if not title.inner_text().strip(): raise AssertionError(f"Missing title for {key}")
    panel.get_by_role("button",name="← رجوع إلى الأقسام").click()
   page.wait_for_url("**/index.html",timeout=10000)
   page.locator(f'#cards article.card[data-cat="{key}"]').wait_for()
  if errors: raise AssertionError("JavaScript errors: "+" | ".join(errors))
  browser.close()
 server.shutdown()
print(f"Dedicated category navigation passed: {len(CATEGORIES)} pages opened and returned on mobile.")
