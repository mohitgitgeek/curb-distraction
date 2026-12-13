"""Explicit, opt-in synchronization of real YouTube browser history."""
import argparse
import getpass
import json
import os
import time
from pathlib import Path
import requests
from src.scraper.browser_history import BrowserHistoryScraper
from src.youtube.api_client import YouTubeAPIClient
from src.cloud_sync import validate_snapshot, MAX_RECORDS

URL = "https://curb-distraction.onrender.com/api/ingest"
CACHE = Path(__file__).resolve().parent / "data" / "cloud_history.json"

def sync(token, days):
    old = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else []
    merged = {(r["url"], r["visited_at"]): r for r in old}
    # Never invoke demo generation. Use offline enrichment on the client.
    client = YouTubeAPIClient()
    client.api_key = ""
    raw = BrowserHistoryScraper().extract_youtube_records(days_back=days)
    enriched = client.enrich_records(raw)
    for row in enriched:
        if row.get("type") == "search":
            row["duration_sec"] = 0
    records = validate_snapshot({"records": enriched})
    for row in records:
        merged[(row["url"], row["visited_at"])] = row
    records = sorted(merged.values(), key=lambda r: r["visited_at"], reverse=True)[:MAX_RECORDS]
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    temp = CACHE.with_suffix(".tmp")
    temp.write_text(json.dumps(records, ensure_ascii=False), encoding="utf-8")
    temp.replace(CACHE)
    if not records:
        print("No real YouTube history found. Nothing uploaded.")
        return
    response = requests.post(URL, json={"records": records}, headers={"Authorization": "Bearer " + token}, timeout=120, allow_redirects=False)
    response.raise_for_status()
    if response.status_code != 200:
        raise RuntimeError("Unexpected server response")
    print("Synced", response.json()["synced_count"], "real history records.")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=30, choices=range(1, 366), metavar="1-365")
    parser.add_argument("--interval", type=int, default=0, help="Repeat interval in seconds (minimum 60); zero runs once")
    args = parser.parse_args()
    if args.interval and args.interval < 60:
        parser.error("Interval must be at least 60 seconds")
    token = os.getenv("FOCUSCURB_SYNC_TOKEN") or getpass.getpass("Render sync token: ")
    if not token:
        parser.error("Token required")
    while True:
        try:
            sync(token, args.days)
        except (requests.RequestException, ValueError, OSError, RuntimeError) as exc:
            print("Sync failed:", type(exc).__name__, "- check connection, token and local cache.")
            if not args.interval:
                raise SystemExit(1)
        if not args.interval:
            break
        time.sleep(args.interval)

if __name__ == "__main__":
    main()
