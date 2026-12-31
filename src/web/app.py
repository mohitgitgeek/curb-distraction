import os
import sys
import hmac
from threading import RLock
from pathlib import Path

# Ensure UTF-8 output on Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Ensure project root is in path
project_root = Path(__file__).resolve().parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from flask import Flask, render_template, request, jsonify, Response
from src.cloud_sync import validate_snapshot
from src.service import YouTubeDistractionService

app = Flask(__name__)
HOSTED = (
    os.getenv("RENDER", "").lower() == "true"
    or os.getenv("VERCEL", "").lower() in ("1", "true")
    or bool(os.getenv("VERCEL_ENV"))
)
if HOSTED:
    # Do not send personal history to external embedding or coaching APIs.
    import src.config as config
    import src.rag.embeddings as embeddings
    import src.rag.coach as coach
    import src.youtube.api_client as youtube
    for module in (config, embeddings, coach):
        module.GEMINI_API_KEY = ""
    youtube.YOUTUBE_API_KEY = ""
service = YouTubeDistractionService()
app.config['MAX_CONTENT_LENGTH'] = 8 * 1024 * 1024
lock = RLock()

@app.before_request
def require_private_access():
    if not HOSTED or request.path == '/healthz':
        return None
    if request.path == '/api/ingest':
        expected = os.getenv('FOCUSCURB_SYNC_TOKEN', '')
        supplied = request.headers.get('Authorization', '')
        if not expected or not hmac.compare_digest(supplied.encode(), ('Bearer ' + expected).encode()):
            return jsonify({'error': 'Unauthorized'}), 401
        return None
    password = os.getenv('FOCUSCURB_DASHBOARD_PASSWORD', '')
    auth = request.authorization
    if not password or not auth or auth.type != 'basic' or auth.username != 'owner' or not hmac.compare_digest((auth.password or '').encode(), password.encode()):
        return Response('Private FocusCurb dashboard', 401, {'WWW-Authenticate': 'Basic realm="FocusCurb", charset="UTF-8"'})
    if request.method not in ('GET', 'HEAD', 'OPTIONS'):
        return jsonify({'error': 'Use the local sync agent for hosted updates'}), 403

@app.after_request
def privacy_headers(response):
    if HOSTED:
        response.headers['Cache-Control'] = 'no-store'
        response.headers['Referrer-Policy'] = 'no-referrer'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
    return response

@app.post('/api/ingest')
def ingest():
    if not HOSTED:
        return jsonify({'error': 'Hosted endpoint only'}), 404
    try:
        records = validate_snapshot(request.get_json(silent=True))
    except ValueError as exc:
        return jsonify({'error': str(exc)}), 400
    with lock:
        count = service.ingest_records(records, local_only=True)
    return jsonify({'status': 'success', 'synced_count': count})

@app.route("/healthz")
def healthz():
    return jsonify({"status": "ok"})

@app.route("/")
def index():
    return render_template("index.html", hosted=HOSTED)

@app.route("/api/metrics")
def api_metrics():
    target_date = request.args.get("date", "").strip() or None
    with lock:
        metrics = service.get_metrics(target_date=target_date, auto_sync=not HOSTED)
    return jsonify(metrics)

@app.route("/api/plan", methods=["GET", "POST"])
def api_plan():
    target_date = request.args.get("date", "").strip() or None
    user_goal = request.args.get("goal", "").strip()
    if request.is_json and request.json:
        user_goal = request.json.get("goal", user_goal)
        target_date = request.json.get("date", target_date)

    if not user_goal:
        user_goal = "Deep work, high focus, and zero mindless scrolling"

    with lock:
        plan = service.get_productivity_plan(target_date=target_date, user_goal=user_goal, auto_sync=not HOSTED)
    return jsonify(plan)

@app.route("/api/search")
def api_search():
    query = request.args.get("q", "").strip()
    if not query:
        return jsonify([])
    with lock:
        results = service.search_rag(query, top_k=6, auto_sync=not HOSTED)
    return jsonify(results)

@app.route("/api/sync", methods=["POST"])
def api_sync():
    days_back = int(request.json.get("days", 14) if request.is_json else 14)
    count = service.sync_history(days_back=days_back)
    return jsonify({"status": "success", "synced_count": count, "mode": "demo" if HOSTED else "local"})

@app.route("/api/seed-range", methods=["POST"])
def api_seed_range():
    start_date = request.json.get("start", "2026-11-02") if request.is_json else "2026-11-02"
    end_date = request.json.get("end", "2026-11-14") if request.is_json else "2026-11-14"
    count = service.seed_date_range(start_date=start_date, end_date=end_date)
    return jsonify({"status": "success", "seeded_count": count, "range": f"{start_date} to {end_date}"})

def start_server(host="127.0.0.1", port=5000, debug=False):
    print(f"[FocusCurb] Starting Dashboard on http://{host}:{port}")
    app.run(host=host, port=port, debug=debug)

if __name__ == "__main__":
    start_server(debug=True)
