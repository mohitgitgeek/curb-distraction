import os
from pathlib import Path
from dotenv import load_dotenv

# Base paths (Vercel serverless filesystem is read-only outside /tmp)
PROJECT_ROOT = Path(__file__).resolve().parent.parent
IS_VERCEL = os.getenv("VERCEL", "").lower() in ("1", "true") or bool(os.getenv("VERCEL_ENV"))
_custom_data_dir = os.getenv("FOCUSCURB_DATA_DIR", "").strip()
if _custom_data_dir:
    DATA_DIR = Path(_custom_data_dir)
elif IS_VERCEL:
    DATA_DIR = Path("/tmp/focuscurb-data")
else:
    DATA_DIR = PROJECT_ROOT / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

# Load environment variables from .env if present
load_dotenv(PROJECT_ROOT / ".env")

# API Keys
YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

# Default database / cache file paths
CACHE_DB_PATH = DATA_DIR / "watch_history.db"
VECTOR_INDEX_PATH = DATA_DIR / "vector_index.json"

# Categorization heuristics
PRODUCTIVE_CATEGORIES = {
    "Education",
    "Science & Technology",
    "Howto & Style",
    "Programming",
    "Tutorial",
    "Lecture",
    "Documentary",
    "Productivity",
    "Books & Literature"
}

DISTRACTIVE_CATEGORIES = {
    "Gaming",
    "Entertainment",
    "Comedy",
    "Shorts",
    "Memes",
    "Celebrity",
    "Vlog",
    "Reaction"
}

NEUTRAL_CATEGORIES = {
    "Music",
    "News & Politics",
    "Film & Animation",
    "Autos & Vehicles",
    "Sports",
    "Pets & Animals",
    "Travel & Events",
    "General"
}
