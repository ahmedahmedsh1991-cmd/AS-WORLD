#!/usr/bin/env python3
"""Fetch publisher-scoped RSS headlines and publish clearly labelled urgent items."""
import json, re, time, urllib.parse, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from pathlib import Path

SOURCES = [
    ("الجزيرة", "site:aljazeera.net"),
    ("العربية", "site:alarabiya.net"),
    ("الحدث", "site:alhadath.net"),
    ("رويترز", "site:reuters.com"),
    ("وكالة الأنباء العراقية", "site:ina.iq"),
    ("السومرية", "site:alsumaria.tv"),
    ("سكاي نيوز عربية", "site:skynewsarabia.com"),
]
URGENT = re.compile(r"(?:\bbreaking\b|\burgent\b|عاجل|خبر\s*عاجل|أنباء\s*عاجلة)", re.I)
NOW = datetime.now(timezone.utc)
CUTOFF = NOW - timedelta(hours=18)
items, seen = [], set()

def txt(node, name):
    el = node.find(name)
    return (el.text or "").strip() if el is not None else ""

for source, query in SOURCES:
    q = urllib.parse.quote(query)
    url = f"https://news.google.com/rss/search?q={q}&hl=ar&gl=IQ&ceid=IQ:ar"
    req = urllib.request.Request(url, headers={"User-Agent": "AS-WORLD-NewsBot/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=18) as response:
            root = ET.fromstring(response.read())
        for item in root.findall(".//item")[:15]:
            title = txt(item, "title")
            link = txt(item, "link")
            pub = txt(item, "pubDate")
            if not title or not link or not URGENT.search(title) or link in seen:
                continue
            try:
                from email.utils import parsedate_to_datetime
                dt = parsedate_to_datetime(pub).astimezone(timezone.utc)
            except Exception:
                continue
            if dt < CUTOFF or dt > NOW + timedelta(minutes=10):
                continue
            seen.add(link)
            items.append({
                "title": title,
                "url": link,
                "source": source,
                "published": dt.isoformat(),
                "timestamp": int(dt.timestamp()),
            })
    except Exception as exc:
        print(f"Feed failed for {source}: {exc}")

items.sort(key=lambda x: x["timestamp"], reverse=True)
payload = {
    "updated_at": NOW.isoformat(),
    "interval_minutes": 10,
    "items": items[:30],
    "note": "يُعرض الخبر كعاجل فقط إذا احتوى عنوان المصدر على علامة عاجل أو Breaking. تحقق من المصدر الأصلي."
}
out = Path("data/breaking.json")
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"Published {len(payload['items'])} urgent headlines")
