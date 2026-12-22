#!/usr/bin/env python3
"""Regression tests for AS WORLD headline classification, deduplication and ranking."""
import ast
import datetime
import re
import unicodedata
from pathlib import Path

source = Path("scripts/fetch_breaking_news.py").read_text(encoding="utf-8")
tree = ast.parse(source)
wanted = {"normalize_title", "contains_term", "classify", "classify_region", "classify_topic", "importance_score"}
nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in wanted]
if {node.name for node in nodes} != wanted:
    raise SystemExit("Could not locate all news classification and ranking functions")
fixed_now = datetime.datetime(2026, 12, 22, 12, 0, tzinfo=datetime.timezone.utc)
namespace = {"re": re, "unicodedata": unicodedata, "NOW": fixed_now}
exec(compile(ast.Module(body=nodes, type_ignores=[]), "fetch_breaking_news.py", "exec"), namespace)

normalize_title = namespace["normalize_title"]
contains_term = namespace["contains_term"]
classify = namespace["classify"]
classify_region = namespace["classify_region"]
classify_topic = namespace["classify_topic"]
importance_score = namespace["importance_score"]

assert normalize_title("خبر مكرر - العربية", "العربية") == normalize_title("خبر مكرر", "العربية")
assert normalize_title("أخبار   جديدة!", "العربية") == normalize_title("أخبار جديدة", "العربية")
assert not contains_term("أشباه الموصلات", "الموصل")
assert contains_term("أخبار مدينة الموصل اليوم", "الموصل")
assert classify("تراجع العقود الآجلة لمؤشر ناسداك مع قيود تصدير أشباه الموصلات", "العربية") == "العالم"
assert classify_region("تراجع العقود الآجلة لمؤشر ناسداك مع قيود تصدير أشباه الموصلات", "العربية") == "world"
assert classify("أخبار مدينة الموصل والخدمات فيها", "العربية") == "العراق"
assert classify_region("أخبار مدينة الموصل والخدمات فيها", "العربية") == "iraq"
assert classify("أسعار الذهب تهبط اليوم", "وكالة الأنباء العراقية") == "الاقتصاد"
assert classify_region("أسعار الذهب تهبط اليوم", "وكالة الأنباء العراقية") == "iraq"
assert classify_topic("أخبار مدينة الموصل والخدمات فيها") == "المحافظات"

base = {"timestamp": int(fixed_now.timestamp()) - 3600, "urgent": False, "region": "world", "category": "العالم"}
fresh = importance_score(dict(base))
iraq = importance_score({**base, "region": "iraq"})
urgent = importance_score({**base, "urgent": True})
older = importance_score({**base, "timestamp": int(fixed_now.timestamp()) - 8 * 3600})
assert urgent["importance_score"] > iraq["importance_score"] > fresh["importance_score"]
assert fresh["importance_score"] > older["importance_score"]
assert "مرتبط بالعراق" in iraq["importance_reasons"]
assert "عاجل حسب علامة المصدر" in urgent["importance_reasons"]
print("News classification, deduplication and importance ranking tests passed.")
