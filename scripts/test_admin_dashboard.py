#!/usr/bin/env python3
"""Static safety and integrity checks for the AS WORLD admin dashboard."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
html = (ROOT / "admin.html").read_text(encoding="utf-8")

def require(condition, message):
    if not condition:
        raise AssertionError(message)

required = [
    'name="robots" content="noindex,nofollow"',
    'id="loginPanel"', 'id="dashboard"', 'id="sendLink"',
    'id="newsMetric"', 'id="sportsMetric"', 'id="sportsHealth"',
    'id="refreshOverview"', 'id="pagesList"', 'id="refreshPages"',
    'id="comments"', 'id="reload"', 'id="logout"',
    'async function loadOverview()', 'async function loadPages()', 'async function loadComments()',
    'supabase.auth.signInWithOtp', 'supabase.auth.onAuthStateChange',
    "String(error.message||error.code||'خطأ غير معروف')",
    'session?.user?.email?.toLowerCase()===ADMIN_EMAIL',
    "sports.last_error?'تنبيه المصدر:",
    "fetch('./sitemap.xml?t='+Date.now(),{cache:'no-store'})",
    "fetch(path+'?t='+Date.now(),{cache:'no-store'})",
]
for item in required:
    require(item in html, f"Admin dashboard missing required feature: {item}")

require('service_role' not in html.lower(), 'Service-role credential must never be exposed in admin.html')
require('site_comments' in html and '.update({status:btn.dataset.status})' in html,
        'Comment moderation update action is missing')
require('إحصائيات زوار' in html, 'Operational metrics must be distinguished from visitor analytics')

for match in re.finditer(r'<a\b[^>]*target=["\']_blank["\'][^>]*>', html, re.I):
    require('noopener' in match.group(0), 'External new-tab link is missing rel=noopener')

print('AS WORLD admin checks passed: OTP allowlist, no service-role key, operational metrics, sitemap directory and moderation controls.')
