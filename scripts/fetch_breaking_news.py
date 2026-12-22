#!/usr/bin/env python3
"""Fetch recent Arabic headlines from publisher-scoped Google News RSS queries."""
import json, re, time, unicodedata, urllib.parse, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from pathlib import Path
from email.utils import parsedate_to_datetime

SOURCES = [
    ("الجزيرة", "site:aljazeera.net"),
    ("العربية", "site:alarabiya.net"),
    ("الحدث", "site:alhadath.net"),
    ("رويترز", "site:reuters.com"),
    ("وكالة الأنباء العراقية", "site:ina.iq"),
    ("السومرية", "site:alsumaria.tv"),
    ("شفق نيوز", "site:shafaq.com"),
    ("روداو", "site:rudaw.net"),
    ("سكاي نيوز عربية", "site:skynewsarabia.com"),
    ("بي بي سي عربي", "site:bbc.com/arabic"),
    ("فرانس 24 عربي", "site:france24.com/ar"),
    ("دويتشه فيله عربية", "site:dw.com/ar"),
    ("العربي الجديد", "site:alaraby.co.uk"),
    ("CNN بالعربية", "site:arabic.cnn.com"),
]
URGENT = re.compile(r"(?:\bbreaking\b|\burgent\b|عاجل|خبر\s*عاجل|أنباء\s*عاجلة)", re.I)
NOW = datetime.now(timezone.utc)
CUTOFF = NOW - timedelta(hours=18)
items, seen, seen_titles = [], set(), set()

def normalize_title(title, source=""):
    """Build a stable key to suppress the same headline repeated across feeds."""
    value = unicodedata.normalize("NFKC", str(title or "")).casefold()
    publisher = str(source or "").strip()
    if publisher:
        value = re.sub(r"\s+[-–|]\s*" + re.escape(publisher) + r"\\s*$", "", value, flags=re.IGNORECASE)
    value = re.sub(r"[\u064B-\u065F\u0670ـ]", "", value)
    value = re.sub(r"[^\w\s]", " ", value, flags=re.UNICODE)
    return " ".join(value.split())


def contains_term(text, term):
    """Match a complete Arabic/Latin word or phrase, not a misleading substring."""
    phrase = str(term or "").strip()
    if not phrase:
        return False
    pattern = r"(?<!\w)" + re.escape(phrase) + r"(?!\w)"
    return re.search(pattern, str(text or ""), flags=re.IGNORECASE) is not None


def classify(title, source):
    t = title.lower()
    s = source.lower()
    groups = [
        ("الاقتصاد", ["اقتصاد", "اقتصادية", "النفط", "الذهب", "الدولار", "الأسواق", "البورصة", "التضخم", "الفائدة", "البنك", "التجارة", "الاستثمار", "أسعار", "نفط", "business", "market"]),
        ("الرياضة", ["كرة القدم", "الدوري", "ريال مدريد", "برشلونة", "ليفربول", "مانشستر", "ميسي", "رونالدو", "كأس العالم", "فيفا", "منتخب", "مباراة", "رياضة", "sport", "football"]),
        ("التكنولوجيا", ["تقنية", "تكنولوجيا", "ذكاء اصطناعي", "الذكاء الاصطناعي", "هاتف", "آيفون", "سامسونغ", "سامسونج", "جوجل", "غوغل", "مايكروسوفت", "إنترنت", "تطبيق", "رقمي", "تقني", "technology", "artificial intelligence"]),
        ("العراق", ["العراق", "بغداد", "البصرة", "أربيل", "كردستان", "النجف", "كربلاء", "الموصل", "الأنبار", "السوداني", "الحكومة العراقية", "نينوى", "كركوك", "ذي قار", "واسط", "السليمانية", "دهوك", "الرمادي", "الحلة", "الناصرية", "الديوانية"]),
    ]
    for category, keywords in groups:
        if any(contains_term(t, word) for word in keywords):
            return category
    if any(contains_term(s, name) for name in ["وكالة الأنباء العراقية", "السومرية", "شفق نيوز", "روداو"]):
        return "العراق"
    return "العالم"

def classify_region(title, source):
    t = title.lower()
    s = source.lower()
    iraqi_sources = ["وكالة الأنباء العراقية", "السومرية", "شفق نيوز", "روداو"]
    iraq_terms = ["العراق", "بغداد", "البصرة", "أربيل", "اربيل", "كردستان", "النجف", "كربلاء", "الموصل", "الأنبار", "نينوى", "كركوك", "ذي قار", "واسط", "السليمانية", "دهوك", "الرمادي", "الحلة", "الناصرية", "الديوانية", "الحكومة العراقية", "البرلمان العراقي", "الدوري العراقي", "المنتخب العراقي"]
    if any(contains_term(s, name) for name in iraqi_sources) or any(contains_term(t, term) for term in iraq_terms):
        return "iraq"
    return "world"


def classify_topic(title):
    t = title.lower()
    groups = [
        ("السياسة", ["سياسة", "سياسي", "حكومة", "برلمان", "انتخابات", "رئيس الوزراء", "رئيس الجمهورية", "وزير", "وزارة", "قانون", "قرار", "دبلوماسية", "مفاوضات", "حزب", "سياسيون", "مجلس النواب"]),
        ("الرياضة", ["كرة القدم", "الدوري", "ريال مدريد", "برشلونة", "ليفربول", "مانشستر", "ميسي", "رونالدو", "كأس العالم", "فيفا", "منتخب", "مباراة", "رياضة", "sport", "football"]),
        ("الاقتصاد", ["اقتصاد", "اقتصادية", "النفط", "الذهب", "الدولار", "الأسواق", "البورصة", "التضخم", "الفائدة", "البنك", "التجارة", "الاستثمار", "أسعار", "نفط", "business", "market"]),
        ("التكنولوجيا", ["تقنية", "تكنولوجيا", "ذكاء اصطناعي", "الذكاء الاصطناعي", "هاتف", "آيفون", "سامسونغ", "سامسونج", "جوجل", "غوغل", "مايكروسوفت", "إنترنت", "تطبيق", "رقمي", "تقني", "technology", "artificial intelligence"]),
        ("العلوم", ["علوم", "علمي", "فضاء", "ناسا", "اكتشاف", "بحث علمي", "مناخ", "بيئة", "طب", "صحة", "دراسة", "scientific", "science"]),
    ]
    for topic, keywords in groups:
        if any(contains_term(t, word) for word in keywords):
            return topic
    return "المحافظات" if classify_region(title, "") == "iraq" else "العالم"


def txt(node, name):
    el = node.find(name)
    return (el.text or "").strip() if el is not None else ""

for source, query in SOURCES:
    q = urllib.parse.quote(query)
    url = f"https://news.google.com/rss/search?q={q}&hl=ar&gl=IQ&ceid=IQ:ar"
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (compatible; AS-WORLD-NewsBot/1.2; +https://github.com/ahmedahmedsh1991-cmd/AS-WORLD)"
    })
    root = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=20) as response:
                root = ET.fromstring(response.read())
            break
        except Exception as exc:
            if attempt == 2:
                print(f"Feed failed for {source} after 3 attempts: {exc}")
            else:
                delay = 2 ** (attempt + 1)
                print(f"Temporary feed issue for {source}; retrying in {delay}s: {exc}")
                time.sleep(delay)
    if root is None:
        time.sleep(1)
        continue
    for entry in root.findall(".//item")[:25]:
        title, link, pub = txt(entry, "title"), txt(entry, "link"), txt(entry, "pubDate")
        if not title or not link or link in seen:
            continue
        title_key = normalize_title(title, source)
        if not title_key or title_key in seen_titles:
            continue
        try:
            dt = parsedate_to_datetime(pub).astimezone(timezone.utc)
        except Exception:
            continue
        if dt < CUTOFF or dt > NOW + timedelta(minutes=10):
            continue
        seen.add(link)
        seen_titles.add(title_key)
        items.append({
            "title": title,
            "url": link,
            "source": source,
            "published": dt.isoformat(),
            "timestamp": int(dt.timestamp()),
            "urgent": bool(URGENT.search(title)),
            "category": classify(title, source),
            "region": classify_region(title, source),
            "topic": classify_topic(title),
        })
    time.sleep(1)

items.sort(key=lambda x: x["timestamp"], reverse=True)
# Keep the newest headlines while avoiding domination by one publisher.
balanced, source_counts = [], {}
for item in items:
    if source_counts.get(item["source"], 0) < 10:
        balanced.append(item)
        source_counts[item["source"]] = source_counts.get(item["source"], 0) + 1
    if len(balanced) >= 80:
        break
if len(balanced) < 80:
    selected_ids = {id(item) for item in balanced}
    balanced.extend(item for item in items if id(item) not in selected_ids and len(balanced) < 80)
items = balanced

def importance_score(item):
    age_hours = max(0.0, (NOW.timestamp() - item["timestamp"]) / 3600)
    score = 100 - min(age_hours, 18) * 2
    reasons = []
    if item.get("urgent"):
        score += 25
        reasons.append("عاجل حسب علامة المصدر")
    if item.get("region") == "iraq":
        score += 8
        reasons.append("مرتبط بالعراق")
    if item.get("category") == "الاقتصاد":
        score += 3
        reasons.append("اقتصاد")
    item["importance_score"] = round(score, 2)
    item["importance_reasons"] = reasons
    return item

items = [importance_score(item) for item in items]
items.sort(key=lambda item: (item["importance_score"], item["timestamp"]), reverse=True)
urgent_count = sum(1 for item in items if item["urgent"])
payload = {
    "updated_at": NOW.isoformat(),
    "interval_minutes": 10,
    "sources_count": len(SOURCES),
    "unique_sources_count": len({item["source"] for item in items}),
    "ranking_method": "recency plus explicit urgent label, Iraq relevance, and economy topic; source-diversified",
    "items": items,
    "urgent_count": urgent_count,
    "note": "الأخبار من موجز Google News المقيّد بمواقع الناشرين المذكورين؛ تُميّز العاجلة فقط عند وجود علامة عاجل أو Breaking في العنوان. تحقق من المصدر الأصلي."
}
out = Path("data/breaking.json")
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"Published {len(payload['items'])} recent headlines; {urgent_count} marked urgent")
