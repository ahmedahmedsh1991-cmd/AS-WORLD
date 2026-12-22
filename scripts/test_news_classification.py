#!/usr/bin/env python3
"""Regression tests for Arabic headline classification."""
import ast
import re
from pathlib import Path

source = Path("scripts/fetch_breaking_news.py").read_text(encoding="utf-8")
tree = ast.parse(source)
wanted = {"contains_term", "classify", "classify_region", "classify_topic"}
nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in wanted]
if {node.name for node in nodes} != wanted:
    raise SystemExit("Could not locate all news classification functions")
namespace = {"re": re}
exec(compile(ast.Module(body=nodes, type_ignores=[]), "fetch_breaking_news.py", "exec"), namespace)

contains_term = namespace["contains_term"]
classify = namespace["classify"]
classify_region = namespace["classify_region"]
classify_topic = namespace["classify_topic"]

assert not contains_term("أشباه الموصلات", "الموصل"), "A substring inside الموصلات must not match الموصل"
assert contains_term("أخبار مدينة الموصل اليوم", "الموصل")
assert classify("تراجع العقود الآجلة لمؤشر ناسداك مع قيود تصدير أشباه الموصلات", "العربية") == "العالم"
assert classify_region("تراجع العقود الآجلة لمؤشر ناسداك مع قيود تصدير أشباه الموصلات", "العربية") == "world"
assert classify("أخبار مدينة الموصل والخدمات فيها", "العربية") == "العراق"
assert classify_region("أخبار مدينة الموصل والخدمات فيها", "العربية") == "iraq"
assert classify("أسعار الذهب تهبط اليوم", "وكالة الأنباء العراقية") == "الاقتصاد"
assert classify_region("أسعار الذهب تهبط اليوم", "وكالة الأنباء العراقية") == "iraq"
assert classify_topic("أخبار مدينة الموصل والخدمات فيها") == "المحافظات"
print("Arabic news classification regression tests passed.")
