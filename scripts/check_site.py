#!/usr/bin/env python3
"""Static integrity checks for every AS WORLD HTML page and its published sitemap."""
import json
import re
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://ahmedahmedsh1991-cmd.github.io/AS-WORLD"
DATA = ROOT / "data" / "breaking.json"
SPORTS_DATA = ROOT / "data" / "sports.json"
SITEMAP = ROOT / "sitemap.xml"

class SiteParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids, self.anchors, self.links, self.scripts = [], [], [], []
        self.current_script = None
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if tag == "a":
            href = attrs.get("href", "")
            self.links.append((href, attrs.get("target"), attrs.get("rel", "")))
            if href.startswith("#") and len(href) > 1:
                self.anchors.append(href[1:])
        if tag == "script":
            script_type = attrs.get("type", "").lower()
            if script_type in ("", "text/javascript", "application/javascript", "module"):
                self.current_script = []
    def handle_data(self, data):
        if self.current_script is not None:
            self.current_script.append(data)
    def handle_endtag(self, tag):
        if tag == "script" and self.current_script is not None:
            self.scripts.append("".join(self.current_script))
            self.current_script = None

def fail(message):
    print("ERROR:", message)
    sys.exit(1)

html_files = [ROOT / "index.html"] + sorted((ROOT / "pages").glob("*.html"))
html_files += [ROOT / name for name in ("privacy.html", "about.html", "editorial-policy.html", "contact.html") if (ROOT / name).is_file()]
if len(html_files) < 2:
    fail("Expected homepage and dedicated guide pages")
all_scripts = []
total_ids = total_links = 0
category_descriptions = {}
for path in html_files:
    html = path.read_text(encoding="utf-8")
    parser = SiteParser()
    parser.feed(html)
    duplicates = sorted({item for item in parser.ids if parser.ids.count(item) > 1})
    if duplicates:
        fail(f"{path.relative_to(ROOT)} has duplicate IDs: {', '.join(duplicates)}")
    missing = sorted(set(parser.anchors) - set(parser.ids))
    if missing:
        fail(f"{path.relative_to(ROOT)} has broken internal anchors: {', '.join(missing)}")
    if not re.search(r"<title>\s*.+?\s*</title>", html, re.I | re.S):
        fail(f"{path.relative_to(ROOT)} is missing a title")
    if not re.search(r'<meta\s+name=["\']description["\']\s+content=["\'][^"\']{40,}', html, re.I):
        fail(f"{path.relative_to(ROOT)} is missing a useful meta description")
    if path.name.startswith("category-"):
        description = re.search(r'<meta\s+name=["\']description["\']\s+content=["\']([^"\']+)', html, re.I)
        if not description:
            fail(f"{path.relative_to(ROOT)} is missing a category meta description")
        if description:
            value = description.group(1).strip()
            if "صفحة مستقلة للوصول إلى المحتوى والخدمات والروابط المرتبطة بالقسم" in value:
                fail(f"{path.relative_to(ROOT)} still has a generic category description")
            category_descriptions[path.relative_to(ROOT).as_posix()] = value
    canonical = re.search(r'<link\s+rel=["\']canonical["\']\s+href=["\']([^"\']+)', html, re.I)
    if not canonical or not canonical.group(1).startswith(BASE):
        fail(f"{path.relative_to(ROOT)} is missing a valid canonical URL")
    for href, target, rel in parser.links:
        if target == "_blank" and "noopener" not in rel:
            fail(f"{path.relative_to(ROOT)} has external new-tab link missing noopener: {href}")
        if href.startswith(("./", "../")):
            local = (path.parent / href.split("#", 1)[0].split("?", 1)[0]).resolve()
            if not local.exists():
                fail(f"{path.relative_to(ROOT)} has broken local link: {href}")
    total_ids += len(parser.ids)
    total_links += len(parser.links)
    all_scripts.extend((path.relative_to(ROOT).as_posix(), s) for s in parser.scripts)

if len(set(category_descriptions.values())) != len(category_descriptions):
    fail("Category pages contain duplicate meta descriptions")
print(f"SEO category descriptions checked: {len(category_descriptions)} unique descriptions.")

# Keep interactive controls predictable and mobile/screen-reader friendly.
for path in html_files:
    html = path.read_text(encoding="utf-8")
    for match in re.finditer(r"<button\b(?![^>]*\btype=)[^>]*>", html, re.I):
        fail(f"{path.relative_to(ROOT)} has button without explicit type: {match.group(0)}")
    for match in re.finditer(r"<input\b[^>]*>", html, re.I):
        tag = match.group(0)
        if not re.search(r"\b(?:aria-label|aria-labelledby|title)\s*=", tag, re.I):
            fail(f"{path.relative_to(ROOT)} has input without an accessible label: {tag}")

# Check literal JavaScript ID lookups against existing or dynamically-created IDs.
homepage = (ROOT / "index.html").read_text(encoding="utf-8")
homepage_parser = SiteParser()
homepage_parser.feed(homepage)
dynamic_ids = set(re.findall(r"\.id\s*=\s*['\"]([^'\"]+)['\"]", homepage))
for element_id in re.findall(r"getElementById\(['\"]([^'\"]+)['\"]\)", homepage):
    if element_id not in homepage_parser.ids and element_id not in dynamic_ids:
        fail("JavaScript references missing element ID: " + element_id)

# Parse every inline JavaScript block with Node.js in the workflow.
with tempfile.TemporaryDirectory() as temp:
    for index, (source, script) in enumerate(all_scripts):
        if not script.strip():
            continue
        script_path = Path(temp) / f"script_{index}.js"
        script_path.write_text(script, encoding="utf-8")
        import subprocess
        result = subprocess.run(["node", "--check", str(script_path)], capture_output=True, text=True)
        if result.returncode:
            fail(f"JavaScript syntax error in {source}: {result.stderr.strip()}")

sports_data = json.loads(SPORTS_DATA.read_text(encoding="utf-8"))
if not isinstance(sports_data.get("days"), dict):
    fail("sports.json days must be an object")
allowed_sports_leagues = {
    "premier league", "english premier league",
    "spanish la liga", "la liga", "laliga",
    "italian serie a", "serie a",
    "iraq stars league", "iraqi stars league", "iraq premier league",
    "iraqi premier league", "iraqi league",
}
for day, matches in sports_data["days"].items():
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day) or not isinstance(matches, list):
        fail("sports.json contains an invalid date or match list")
    for index, match in enumerate(matches):
        if not isinstance(match, dict) or not match.get("home") or not match.get("away"):
            fail(f"sports match {day}[{index}] is missing a team")
        if str(match.get("league", "")).strip().casefold() not in allowed_sports_leagues:
            fail(f"sports match {day}[{index}] belongs to an unapproved league: {match.get('league')}")
        if match.get("kickoff_utc") and not str(match["kickoff_utc"]).startswith("20"):
            fail(f"sports match {day}[{index}] has an invalid kickoff timestamp")

data = json.loads(DATA.read_text(encoding="utf-8"))
items = data.get("items")
if not isinstance(items, list):
    fail("breaking.json items must be a list")
allowed = {"العراق", "العالم", "الاقتصاد", "الرياضة", "التكنولوجيا"}
for index, item in enumerate(items):
    if not isinstance(item, dict):
        fail(f"News item {index} is not an object")
    if item.get("category") not in allowed:
        fail(f"News item {index} has missing/invalid category")
    if item.get("url") and not item["url"].startswith("https://"):
        fail(f"News item {index} has a non-HTTPS URL")
    if not item.get("title") or not item.get("source"):
        fail(f"News item {index} is missing title or source")

# Ensure sitemap is valid XML and lists every HTML page exactly once.
try:
    root = ET.parse(SITEMAP).getroot()
except ET.ParseError as exc:
    fail(f"sitemap.xml is invalid XML: {exc}")
ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
listed = [node.text for node in root.findall("sm:url/sm:loc", ns)]
expected = {BASE + "/"} | {BASE + "/" + p.relative_to(ROOT).as_posix() for p in html_files if p.name != "index.html"}
if len(listed) != len(set(listed)):
    fail("sitemap.xml contains duplicate URLs")
if set(listed) != expected:
    missing = sorted(expected - set(listed))
    stale = sorted(set(listed) - expected)
    fail(f"sitemap coverage mismatch; missing={missing}; stale={stale}")

print(f"AS WORLD checks passed: {len(html_files)} HTML pages, {total_ids} IDs, {total_links} links, {len(items)} news items, sports dates={len(sports_data['days'])}, sitemap complete, inline JavaScript syntax valid.")
