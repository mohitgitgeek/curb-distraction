"""Validation for the single-owner cloud ingestion boundary."""
from datetime import datetime, timezone
from urllib.parse import urlsplit
from src.scraper.browser_history import extract_video_id, extract_search_query
from src.config import PRODUCTIVE_CATEGORIES, DISTRACTIVE_CATEGORIES, NEUTRAL_CATEGORIES

MAX_RECORDS = 5000
CATEGORIES = PRODUCTIVE_CATEGORIES | DISTRACTIVE_CATEGORIES | NEUTRAL_CATEGORIES | {"People & Blogs", "Short Movies", "Nonprofits & Activism", "Movies", "Anime/Animation", "Action/Adventure", "Shows", "Trailers", "Videoblogging"}

def validate_snapshot(payload):
    if not isinstance(payload, dict) or not isinstance(payload.get("records"), list):
        raise ValueError("Expected a records list")
    rows = payload["records"]
    if len(rows) > MAX_RECORDS:
        raise ValueError("Too many records")
    result = []
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Invalid record")
        def string(key, limit, default=""):
            value = row.get(key, default)
            if value is None:
                return default
            if not isinstance(value, str) or len(value) > limit:
                raise ValueError("Invalid " + key)
            return value
        url = string("url", 2048)
        try:
            parts = urlsplit(url)
            if parts.scheme != "https" or parts.hostname not in {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"} or parts.username or parts.password or parts.port is not None:
                raise ValueError("Invalid YouTube URL")
            dt = datetime.fromisoformat(string("visited_at", 64).replace("Z", "+00:00"))
            if dt.tzinfo is None:
                raise ValueError("Timezone required")
            dt = dt.astimezone(timezone.utc)
        except (ValueError, TypeError):
            raise ValueError("Invalid URL or timestamp") from None
        vid, query = extract_video_id(url), extract_search_query(url)
        if not vid and not query:
            raise ValueError("Not a YouTube history record")
        kind = "shorts" if parts.path.startswith("/shorts/") else ("video" if vid else "search")
        duration = row.get("duration_sec", 0)
        if type(duration) is not int or not 0 <= duration <= 86400:
            raise ValueError("Invalid duration")
        if kind == "search":
            duration = 0
        cat = string("category", 80, "General")
        if cat not in CATEGORIES:
            cat = "General"
        if kind == "shorts":
            cat = "Shorts"
        result.append(dict(type=kind, url=url, video_id=vid, search_query=query,
            title=string("title", 500), channel=string("channel", 300, "Unknown"),
            category=cat, duration_sec=duration, visited_at=dt.isoformat(),
            date=dt.strftime("%Y-%m-%d"), hour=dt.hour, browser="Local sync",
            tags=[], description=""))
    return result
