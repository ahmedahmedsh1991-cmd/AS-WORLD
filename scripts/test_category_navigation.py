#!/usr/bin/env python3
"""Mobile smoke-test for every standalone AS WORLD category page (without iframes)."""
import http.server, socketserver, threading
from pathlib import Path
import re
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
CATEGORIES = {
 "news":"category-news.html","jobs":"category-jobs.html","ai":"category-ai.html",
 "tech":"category-tech.html","learn":"category-learning.html","sports":"category-sports.html",
 "business":"category-business.html","tools":"category-tools.html","health":"category-health.html",
 "religion":"category-religion.html","fun":"category-entertainment.html","travel":"category-travel.html",
 "shopping":"category-shopping.html","cars":"category-cars.html","food":"category-food.html",
 "music":"category-music.html","design":"category-design.html","language":"category-language.html",
 "places":"category-places.html", "services":"category-life-services.html", "knowledge":"category-knowledge.html"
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
  # Provide a deterministic Leaflet stub before page scripts run; this tests app wiring without external CDN dependency.
  page.add_init_script("""window.L={map:function(el){const container=document.createElement('div');container.className='leaflet-container';container.style.cssText='width:100%;height:100%;position:relative';el.appendChild(container);return {el:container,setView:function(){return this},invalidateSize:function(){return this},fitBounds:function(){return this},removeLayer:function(){return this}}},tileLayer:function(){return {on:function(){return this},addTo:function(map){const tile=document.createElement('div');tile.className='leaflet-tile';tile.style.cssText='display:block;width:100%;height:100%;background:#ddd';map.el.appendChild(tile);return this}}},marker:function(){return {addTo:function(){return this},bindPopup:function(){return this},on:function(){return this},getLatLng:function(){return {lat:33.31,lng:44.36}},openPopup:function(){return this},remove:function(){return this}}},featureGroup:function(){return {getBounds:function(){return {pad:function(){return this}}}}}};""")
  base=f"http://127.0.0.1:{server.server_address[1]}"
  page.goto(base+"/index.html",wait_until="domcontentloaded")
  home_width=page.locator("html").evaluate("(el)=>el.scrollWidth")
  home_viewport=page.locator("html").evaluate("(el)=>el.clientWidth")
  if home_width>home_viewport+2:
   raise AssertionError(f"Homepage has horizontal overflow on mobile: {home_width}>{home_viewport}")
  for test_width in (320,360,430):
   page.set_viewport_size({"width":test_width,"height":844})
   width=page.locator("html").evaluate("(el)=>el.scrollWidth")
   viewport=page.locator("html").evaluate("(el)=>el.clientWidth")
   if width>viewport+2:
    offenders=page.locator("body *").evaluate_all("(els)=>els.map(el=>({tag:el.tagName,id:el.id,cls:typeof el.className==='string'?el.className:'',right:Math.round(el.getBoundingClientRect().right),left:Math.round(el.getBoundingClientRect().left),width:Math.round(el.getBoundingClientRect().width)})).filter(x=>x.right>innerWidth+2||x.left< -2).sort((a,b)=>b.right-a.right).slice(0,12)")
    raise AssertionError(f"Homepage overflows at {test_width}px: {width}>{viewport}; offenders={offenders}")
  page.set_viewport_size({"width":390,"height":844})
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
   if page.locator("#section-app").count(): raise AssertionError(f"{key} still uses an iframe")
   panel=page.locator("#categoryScreen.visible")
   panel.wait_for(timeout=20000)
   document_width=page.locator("html").evaluate("(el)=>el.scrollWidth")
   viewport_width=page.locator("html").evaluate("(el)=>el.clientWidth")
   if document_width>viewport_width+2:
    raise AssertionError(f"{key} category has horizontal overflow on mobile: {document_width}>{viewport_width}")
   for test_width in (320,360,430):
    page.set_viewport_size({"width":test_width,"height":844})
    width=page.locator("html").evaluate("(el)=>el.scrollWidth")
    viewport=page.locator("html").evaluate("(el)=>el.clientWidth")
    if width>viewport+2:
     raise AssertionError(f"{key} category overflows at {test_width}px: {width}>{viewport}")
   page.set_viewport_size({"width":390,"height":844})
   title=panel.locator(".category-screen-title")
   if not title.inner_text().strip(): raise AssertionError(f"Missing title for {key}")
   if key=="religion" and panel.locator("a.religion-choice").count()!=4:
    raise AssertionError("Islamic hub must show four clear paths")
   if key=="religion":
    choices=panel.locator("a.religion-choice")
    if choices.count()!=4: raise AssertionError("Islamic hub must show four clear paths")
    for index in range(4):
     if not choices.nth(index).is_visible(): raise AssertionError(f"Islamic path {index+1} is hidden")
   if key=="places":
    places=panel.locator(".places-hub-copy")
    form=places.locator(".places-search-form")
    if not form.is_visible(): raise AssertionError("Places search form is hidden")
    if places.locator("#asPlacesMap").count()!=0 and places.locator('[data-clone-id="asPlacesMap"]').count()==0:
     raise AssertionError("Places map container was not preserved in the cloned section")
    width=page.locator("html").evaluate("(el)=>el.scrollWidth")
    viewport=page.locator("html").evaluate("(el)=>el.clientWidth")
    if width>viewport+2:
     offenders=places.locator("*").evaluate_all("(els)=>els.map(el=>({tag:el.tagName,id:el.id,cls:typeof el.className==='string'?el.className:'',left:Math.round(el.getBoundingClientRect().left),right:Math.round(el.getBoundingClientRect().right),width:Math.round(el.getBoundingClientRect().width),scroll:el.scrollWidth,client:el.clientWidth})).filter(x=>x.right>innerWidth+2||x.left< -2||x.scroll>x.client+2).sort((a,b)=>b.right-a.right).slice(0,20)")
     raise AssertionError(f"Places section causes horizontal overflow: {width}>{viewport}; offenders={offenders}")
    query_box=places.locator('[data-clone-id="asPlacesQuery"]')
    query_label=places.locator('label[for="asPlacesQuery"]')
    query_box_width=query_box.evaluate("(el)=>el.getBoundingClientRect().width")
    label_display=query_label.evaluate("(el)=>getComputedStyle(el).display")
    map_box=places.locator('[data-clone-id="asPlacesMap"]')
    map_height=map_box.evaluate("(el)=>el.getBoundingClientRect().height")
    if label_display!="block" or query_box_width<viewport*.75:
     raise AssertionError("Places form fields are not vertically stacked and full width")
    if map_height<280: raise AssertionError(f"Places map has no visible height: {map_height}")
    map_box.locator(".leaflet-container").wait_for(state="attached",timeout=7000)
    map_box.locator(".leaflet-tile").wait_for(state="attached",timeout=7000)
    page.route(re.compile(r"^https://photon[.]komoot[.]io/api/.*"), lambda route: route.fulfill(status=503, body="unavailable"))
    fallback_requests=[]
    fallback_payload='{"type":"FeatureCollection","features":[{"type":"Feature","geometry":{"type":"Point","coordinates":[44.36,33.31]},"properties":{"name":"مستشفى تجريبي","display_name":"مستشفى تجريبي، بغداد، العراق","type":"sports","category":"sports","address":{"city":"بغداد","country":"العراق"}}}]}'
    page.route(re.compile(r"^https://nominatim[.]openstreetmap[.]org/search.*"), lambda route: (fallback_requests.append(route.request.url), route.fulfill(status=200, content_type="application/geo+json", body=fallback_payload)))
    places.locator('[data-clone-id="asPlacesQuery"]').fill("مستشفى")
    form.locator("button[type=submit]").click()
    places.locator(".places-result").first.wait_for(timeout=15000)
    if not fallback_requests: raise AssertionError("Nominatim fallback was not requested after Photon failed")
    category_text=places.locator(".places-result").first.inner_text()
    if "التصنيف: مستشفى" not in category_text: raise AssertionError("Hospital category was not normalized to Arabic hospital")
   panel.get_by_role("button",name="← العودة إلى الصفحة الرئيسية").click()
   page.wait_for_url("**/index.html",timeout=10000)
   shortcuts=page.locator(".as3-shortcuts a")
   if shortcuts.count()!=21: raise AssertionError(f"Homepage must show exactly 21 primary category icons after returning from {key}")
   hrefs=[link.get_attribute("href") for link in shortcuts.all()]
   if len(set(hrefs))!=21: raise AssertionError("Homepage category icons must have 21 unique destinations")
   for href in hrefs:
    if not href or not (ROOT / href).is_file(): raise AssertionError(f"Homepage category destination is missing: {href}")
   if not shortcuts.first.is_visible(): raise AssertionError("Primary category grid is hidden after returning home")
  if errors: raise AssertionError("JavaScript errors: "+" | ".join(errors))
  # Verify the no-Leaflet fallback still renders an OpenStreetMap embed.
  fallback_page=browser.new_page(viewport={"width":390,"height":844},is_mobile=True)
  fallback_page.add_init_script("delete window.L;")
  fallback_page.route("**/leaflet.js*",lambda route:route.abort())
  fallback_page.goto(base+"/pages/category-places.html",wait_until="domcontentloaded")
  fallback_map=fallback_page.locator("#categoryScreen.visible [data-clone-id=\"asPlacesMap\"] iframe")
  fallback_map.wait_for(state="attached",timeout=15000)
  if not fallback_map.get_attribute("src").startswith("https://www.openstreetmap.org/export/embed.html"):
   raise AssertionError("OpenStreetMap iframe fallback did not initialize")
  fallback_page.close()
  # Verify a failed homepage fetch shows a clear recovery message instead of a blank page.
  error_page=browser.new_page(viewport={"width":390,"height":844},is_mobile=True)
  error_page.route("**/index.html",lambda route:route.abort())
  error_page.goto(base+"/pages/category-entertainment.html",wait_until="domcontentloaded")
  error_page.get_by_role("heading",name="تعذر فتح القسم").wait_for(timeout=10000)
  recovery=error_page.get_by_role("link",name="العودة إلى الصفحة الرئيسية")
  if recovery.count()!=1 or recovery.get_attribute("href")!="../index.html":
   raise AssertionError("Standalone page failure does not provide a valid homepage recovery link")
  error_page.close()
  browser.close()
 server.shutdown()
print(f"Standalone category navigation passed: {len(CATEGORIES)} pages opened and returned on mobile; no iframes.")
