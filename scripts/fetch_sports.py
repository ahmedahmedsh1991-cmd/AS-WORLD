#!/usr/bin/env python3
"""Refresh AS WORLD football fixtures using the SportAPI free API key."""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "sports.json"
TZ = ZoneInfo("Asia/Baghdad")
BASE = "https://sportapi.ai/api/fixtures/date/"
TIMEOUT = 25
LOGO_DIR = ROOT / "assets" / "sports-teams"
MAX_NEW_LOGOS_PER_RUN = 150


def request_day(day, api_key):
    req = Request(BASE + day.isoformat(), headers={
        "X-Api-Key": api_key,
        "Accept": "application/json",
        "User-Agent": "AS-WORLD-sports-board/1.0",
    })
    with urlopen(req, timeout=TIMEOUT) as response:
        payload = json.loads(response.read().decode("utf-8"))
    if not payload.get("success") or not isinstance(payload.get("data"), list):
        raise ValueError("Sports provider returned an unexpected response for " + day.isoformat())
    return payload["data"]


ALLOWED_LEAGUES = {
    "premier league", "english premier league",
    "spanish la liga", "la liga", "laliga",
    "italian serie a", "serie a",
    "iraq stars league", "iraqi stars league", "iraq premier league",
    "iraqi premier league", "iraqi league",
}


def is_allowed_league(name):
    return str(name or "").strip().casefold() in ALLOWED_LEAGUES


def log_provider_leagues(day, items):
    """Expose competition labels in Actions logs to diagnose missing allowed leagues."""
    names = sorted({
        str(item.get("league_name") or "(missing league_name)").strip()
        for item in items if isinstance(item, dict)
    })
    print("Provider competitions for", day.isoformat(), ":", json.dumps(names, ensure_ascii=False))


def clean_match(item, day):
    if not isinstance(item, dict):
        return None
    home = item.get("home_team")
    away = item.get("away_team")
    if not home or not away:
        return None
    kickoff = item.get("kickoff_utc")
    if not kickoff:
        # Provider's datetime is CET/CEST when a UTC timestamp is not supplied.
        local_text = item.get("datetime")
        if local_text:
            try:
                from zoneinfo import ZoneInfo
                kickoff = datetime.strptime(local_text, "%Y-%m-%d %H:%M:%S").replace(
                    tzinfo=ZoneInfo("Europe/Berlin")
                ).astimezone(ZoneInfo("UTC")).isoformat().replace("+00:00", "Z")
            except ValueError:
                kickoff = None
    return {
        "id": item.get("id"),
        "date": day.isoformat(),
        "kickoff_utc": kickoff,
        "status": item.get("status") or "Scheduled",
        "minute": item.get("minute"),
        "league": item.get("league_name") or "بطولة غير محددة",
        "league_zone": item.get("league_zone") or "",
        "stage": item.get("stage") or "",
        "home": str(home),
        "away": str(away),
        "home_id": item.get("home_id"),
        "away_id": item.get("away_id"),
        "home_logo": item.get("home_logo"),
        "away_logo": item.get("away_logo"),
        "home_score": item.get("home_score"),
        "away_score": item.get("away_score"),
        "penalty_home": item.get("penalty_home"),
        "penalty_away": item.get("penalty_away"),
        "winner": item.get("winner"),
    }


def download_team_logos(days, api_key):
    """Cache official team logo images locally; never expose the API key in the browser."""
    LOGO_DIR.mkdir(parents=True, exist_ok=True)
    team_ids = set()
    for matches in days.values():
        for match in matches:
            for key in ("home_id", "away_id"):
                value = match.get(key)
                if isinstance(value, int) or (isinstance(value, str) and value.isdigit()):
                    team_ids.add(str(value))
    downloaded = 0
    for team_id in sorted(team_ids, key=lambda value: int(value)):
        target = LOGO_DIR / (team_id + ".png")
        if target.is_file() and target.stat().st_size > 100:
            continue
        if downloaded >= MAX_NEW_LOGOS_PER_RUN:
            print("Logo download cap reached; remaining logos will be fetched on a later refresh.")
            break
        req = Request("https://sportapi.ai/api/teams/" + team_id + "/logo", headers={
            "X-Api-Key": api_key,
            "Accept": "image/png,image/*",
            "User-Agent": "AS-WORLD-sports-board/1.0",
        })
        try:
            with urlopen(req, timeout=TIMEOUT) as response:
                content_type = response.headers.get("Content-Type", "").lower()
                image_data = response.read(2_000_001)
            if content_type.startswith("image/") and 100 < len(image_data) <= 2_000_000:
                target.write_bytes(image_data)
                downloaded += 1
            else:
                print("No usable logo for team", team_id)
        except (HTTPError, URLError, TimeoutError, OSError) as exc:
            print("Logo fetch failed for team", team_id, ":", exc)
    for matches in days.values():
        for match in matches:
            for side in ("home", "away"):
                team_id = match.get(side + "_id")
                logo = LOGO_DIR / (str(team_id) + ".png") if team_id is not None else None
                match[side + "_logo_path"] = ("./assets/sports-teams/" + str(team_id) + ".png") if logo and logo.is_file() else None
    print("New team logos cached:", downloaded)


def load_existing():
    try:
        return json.loads(OUTPUT.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"days": {}}


def save(payload):
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=OUTPUT.parent, delete=False) as tmp:
        json.dump(payload, tmp, ensure_ascii=False, separators=(",", ":"))
        tmp.write("\n")
        temp_name = tmp.name
    os.replace(temp_name, OUTPUT)


def main():
    api_key = os.environ.get("SPORTS_API_KEY", "").strip()
    if not api_key:
        print("SPORTS_API_KEY is not configured; keeping the sports feed empty until the owner adds the repository secret.")
        return 0

    now = datetime.now(TZ)
    today = now.date()
    existing = load_existing()
    days = existing.get("days") if isinstance(existing.get("days"), dict) else {}
    today_key = today.isoformat()
    errors = []

    # Refresh today's games every 15 minutes for live score/status changes.
    try:
        raw_matches = request_day(today, api_key)
        log_provider_leagues(today, raw_matches)
        matches = [clean_match(x, today) for x in raw_matches]
        days[today_key] = [x for x in matches if x and is_allowed_league(x["league"])]
        print("Updated today's fixtures:", len(days[today_key]))
    except (HTTPError, URLError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
        errors.append("today: " + str(exc))
        print(errors[-1], file=sys.stderr)

    # Refresh the next seven days once per Baghdad calendar day.
    # If any request fails, retry the schedule batch no more than once every six hours.
    schedule_retry_for = existing.get("schedule_retry_for")
    schedule_retry_after = None
    if schedule_retry_for == today_key and existing.get("schedule_retry_after"):
        try:
            schedule_retry_after = datetime.fromisoformat(existing["schedule_retry_after"])
        except (TypeError, ValueError):
            schedule_retry_after = None

    should_refresh_schedule = (
        existing.get("schedule_updated_for") != today_key
        and (schedule_retry_after is None or now >= schedule_retry_after)
    )
    if should_refresh_schedule:
        schedule_failed = False
        for offset in range(1, 8):
            day = today + timedelta(days=offset)
            try:
                raw_matches = request_day(day, api_key)
                log_provider_leagues(day, raw_matches)
                matches = [clean_match(x, day) for x in raw_matches]
                days[day.isoformat()] = [x for x in matches if x and is_allowed_league(x["league"])]
                print("Updated", day.isoformat(), "fixtures:", len(days[day.isoformat()]))
            except (HTTPError, URLError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
                schedule_failed = True
                errors.append(day.isoformat() + ": " + str(exc))
                print(errors[-1], file=sys.stderr)
        if schedule_failed:
            schedule_updated_for = None
            schedule_retry_for = today_key
            schedule_retry_after = (now + timedelta(hours=6)).isoformat()
            print("Upcoming schedule refresh will retry after:", schedule_retry_after)
        else:
            schedule_updated_for = today_key
            schedule_retry_for = None
            schedule_retry_after = None
    else:
        schedule_updated_for = existing.get("schedule_updated_for")
        schedule_retry_for = existing.get("schedule_retry_for")
        schedule_retry_after = existing.get("schedule_retry_after")

    # Retain only today and the next seven days, and purge any old unfiltered fixtures.
    keep = {(today + timedelta(days=i)).isoformat() for i in range(8)}
    days = {key: [match for match in value if is_allowed_league(match.get("league"))]
            for key, value in days.items() if key in keep}
    download_team_logos(days, api_key)
    payload = {
        "provider": "SportAPI",
        "provider_url": "https://sportapi.ai/",
        "timezone": "Asia/Baghdad",
        "updated_at": now.isoformat(),
        "schedule_updated_for": schedule_updated_for,
        "schedule_retry_for": schedule_retry_for,
        "schedule_retry_after": schedule_retry_after,
        "refresh_interval_minutes": 15,
        "days": days,
        "last_error": errors[-1] if errors else None,
    }
    save(payload)
    return 0 if today_key in days else 1


if __name__ == "__main__":
    raise SystemExit(main())
