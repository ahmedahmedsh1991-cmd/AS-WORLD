#!/usr/bin/env python3
"""Static integrity checks for the AS WORLD site."""
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / "index.html"
DATA = ROOT / "data" / "breaking.json"

class SiteParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.anchors = []
        self.links = []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if tag == "a":
            href = attrs.get("href", "")
            if href.startswith("#") and len(href) > 1:
                self.anchors.append(href[1:])
            if href.startswith("https://"):
                self.links.append((href, attrs.get("target"), attrs.get("rel", "")))

def fail(message):
    print("ERROR:", message)
    sys.exit(1)

html = HTML.read_text(encoding="utf-8")
parser = SiteParser()
parser.feed(html)
duplicates = sorted({item for item in parser.ids if parser.ids.count(item) > 1})
if duplicates:
    fail("Duplicate HTML IDs: " + ", ".join(duplicates))
missing = sorted(set(parser.anchors) - set(parser.ids))
if missing:
    fail("Broken internal anchors: " + ", ".join(missing))
for href, target, rel in parser.links:
    if target == "_blank" and "noopener" not in rel:
        fail("External new-tab link missing rel=noopener: " + href)

dynamic_ids = set(re.findall(r"\.id\s*=\s*['\"]([^'\"]+)['\"]", html))
for element_id in re.findall(r"getElementById\(['\"]([^'\"]+)['\"]\)", html):
    if element_id not in parser.ids and element_id not in dynamic_ids:
        fail("JavaScript references missing element ID: " + element_id)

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
print(f"AS WORLD checks passed: {len(parser.ids)} IDs, {len(parser.anchors)} internal links, {len(items)} news items.")
