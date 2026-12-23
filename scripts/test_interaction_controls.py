#!/usr/bin/env python3
"""Guard per-item discussions and likes against regressions in homepage/category views."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
html = (ROOT / "index.html").read_text(encoding="utf-8")

def require(condition, message):
    if not condition:
        raise AssertionError(message)

require("function aswAttachItemDiscussions(root=document)" in html,
        "Per-item discussion initializer is missing")
require("aswThreadMarkup(type,key" in html,
        "Each news/match card must receive its own thread")
require("class=\"asw-subject-like\"" in html,
        "Per-item like control is missing")
require("site_subject_likes" in html and "site_comments" in html,
        "Supabase persistence endpoints are missing")
require("function aswBindClonedInteractions(root)" in html,
        "Cloned category interaction binder is missing")
require("aswBindClonedInteractions(copy);" in html,
        "Category screen does not bind cloned interactions")
require("event.target.closest('.asw-subject-like')" in html,
        "Like click delegation must work in both original and cloned views")
require("event.target.closest('#categoryScreen .asw-subject-like')" not in html,
        "Like click handler must not be restricted to only one view")
require("data-asw-match-id" in html,
        "Sports matches need stable IDs for independent discussions")
require("MutationObserver" in html and "aswAttachItemDiscussions(node" in html,
        "Dynamically rendered cards must receive discussion controls")

require('data-brief-category="السياسة"' in html and 'data-brief-category="العلوم"' in html,
        "Daily brief must expose politics and science filters")

print("Interaction integrity passed: per-item threads, likes, cloned views and dynamic cards.")
