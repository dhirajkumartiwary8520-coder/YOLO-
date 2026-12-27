"""FoodLoop backend: Flask + SQLite."""
import json
import math
import logging
import os
import sqlite3
import time
import urllib.request
import uuid
import secrets
from collections import defaultdict, deque
from datetime import datetime
from functools import wraps

from flask import Flask, g, jsonify, render_template, request


ENV_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")


def load_env_file(path=ENV_FILE):
    """Read KEY=VALUE lines from .env into the environment. Blank values and placeholders are ignored."""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = (part.strip().strip("\"'") for part in line.split("=", 1))
            if value and not value.startswith("replace-with") and key not in os.environ:
                os.environ[key] = value


def ensure_demo_secrets(path=ENV_FILE, announce=True):
    """Local runs: create the agency PIN and admin token once, save them in .env, show them in the terminal."""
    makers = {"FOODLOOP_AGENCY_PIN": lambda: f"{secrets.randbelow(10**6):06d}",
              "FOODLOOP_ADMIN_TOKEN": lambda: secrets.token_urlsafe(12)}
    created = {name: make() for name, make in makers.items() if not os.environ.get(name)}
    if created:
        os.environ.update(created)
        with open(path, "a", encoding="utf-8") as f:
            f.write("\n" + "".join(f"{k}={v}\n" for k, v in created.items()))
    if announce and os.environ.get("WERKZEUG_RUN_MAIN") != "true":  # print once, not again after auto-reload
        print("\n  FoodLoop access codes (saved in .env):")
        print(f"    Agency PIN  : {os.environ['FOODLOOP_AGENCY_PIN']}")
        print(f"    Admin token : {os.environ['FOODLOOP_ADMIN_TOKEN']}\n")


load_env_file()  # must run before the settings below are read

app = Flask(__name__)
DB = os.environ.get("FOODLOOP_DB", os.path.join(os.path.dirname(__file__), "foodloop.db"))
TIME_FORMAT = "%Y-%m-%dT%H:%M"
RATE_PER_MINUTE = int(os.environ.get("FOODLOOP_RATE", "20"))
HTTPS = os.environ.get("FOODLOOP_HTTPS") == "1"
GOOGLE_MAPS_API_KEY = os.environ.get("GOOGLE_MAPS_API_KEY", "")
app.config["GOOGLE_MAPS_API_KEY"] = GOOGLE_MAPS_API_KEY

app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_SECURE=HTTPS, MAX_CONTENT_LENGTH=6 * 1024 * 1024)

try:  # optional: pip install flask-compress brotli
    from flask_compress import Compress
    app.config["COMPRESS_ALGORITHM"] = ["br", "gzip"]
    Compress(app)
except ImportError:
    pass

SCHEMA = """
CREATE TABLE IF NOT EXISTS agencies (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, verified INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS listings (
    id INTEGER PRIMARY KEY, food TEXT NOT NULL, quantity INTEGER NOT NULL,
    provider TEXT, location TEXT, lat REAL, lng REAL, prepared_at TEXT, deadline TEXT NOT NULL,
    status TEXT DEFAULT 'available', agency_id INTEGER, picked_at TEXT, image TEXT,
    food_type TEXT DEFAULT 'vegetarian', allergens TEXT DEFAULT '', storage TEXT DEFAULT '',
    condition_confirmed INTEGER DEFAULT 0, pickup_code TEXT);
CREATE TABLE IF NOT EXISTS idempotency (key TEXT PRIMARY KEY, listing_id INTEGER);
CREATE INDEX IF NOT EXISTS idx_listings_status_deadline ON listings (status, deadline);
CREATE INDEX IF NOT EXISTS idx_listings_agency ON listings (agency_id);
"""
SEED_AGENCIES = [("City Community Kitchen", 1), ("Helping Hands", 1), ("New Volunteers (pending)", 0)]
LISTING_SQL = "SELECT l.*, a.name AS agency FROM listings l LEFT JOIN agencies a ON a.id = l.agency_id"


# ---- logging: one JSON line per API request ----
class JsonFormatter(logging.Formatter):
    def format(self, record):
        return json.dumps({"time": self.formatTime(record), "level": record.levelname,
                           "msg": record.getMessage(), **getattr(record, "fields", {})})


log = logging.getLogger("foodloop")
if not log.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    log.addHandler(handler)
log.setLevel(logging.INFO)
log.propagate = False


@app.before_request
def start_timer():
    g.t0, g.rid = time.perf_counter(), uuid.uuid4().hex[:8]


@app.after_request
def finish_request(response):
    if request.path.startswith("/api/"):
        log.info("request", extra={"fields": {
            "rid": g.rid, "method": request.method, "path": request.path, "status": response.status_code,
            "ms": round((time.perf_counter() - g.t0) * 1000)}})
    response.headers.update({"X-Request-ID": g.rid, "X-Content-Type-Options": "nosniff",
                             "X-Frame-Options": "DENY", "Referrer-Policy": "same-origin"})
    if HTTPS:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


# ---- database helpers ----
def connection():
    if "db" not in g:
        g.db = sqlite3.connect(DB, timeout=5)  # do not wait forever for a lock
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_connection(_):
    db = g.pop("db", None)
    if db:
        db.close()


def select(sql, args=()):
    return [dict(row) for row in connection().execute(sql, args).fetchall()]


def execute(sql, args=()):
    cursor = connection().execute(sql, args)
    connection().commit()
    return cursor


def init_db():
    with sqlite3.connect(DB) as db:
        db.executescript(SCHEMA)
        # Safe, additive migration for databases created by earlier FoodLoop versions.
        columns = {row[1] for row in db.execute("PRAGMA table_info(listings)")}
        migrations = {
            "image": "TEXT",
            "food_type": "TEXT DEFAULT 'vegetarian'",
            "allergens": "TEXT DEFAULT ''",
            "storage": "TEXT DEFAULT ''",
            "condition_confirmed": "INTEGER DEFAULT 0",
            "pickup_code": "TEXT",
        }
        for column, definition in migrations.items():
            if column not in columns:
                db.execute(f"ALTER TABLE listings ADD COLUMN {column} {definition}")
        if not db.execute("SELECT 1 FROM agencies").fetchone():
            db.executemany("INSERT INTO agencies (name, verified) VALUES (?, ?)", SEED_AGENCIES)


# ---- small utilities ----
def now():
    return datetime.now().strftime(TIME_FORMAT)


def fail(message, code=400):
    return jsonify(error=message), code


def payload():
    return (request.get_json(silent=True) or {}) if request.is_json else request.form


def int_arg(name, default, low, high):
    try:
        value = int(request.args.get(name, default))
    except ValueError:
        value = default
    return max(low, min(high, value))


_hits = defaultdict(deque)


def rate_limited(fn):
    """Simple per-IP limit. Works for one server process; use Redis when you run several."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        hits, t = _hits[(fn.__name__, request.remote_addr)], time.time()
        while hits and t - hits[0] > 60:
            hits.popleft()
        if len(hits) >= RATE_PER_MINUTE:
            return fail("Too many requests. Please wait a minute.", 429)
        hits.append(t)
        return fn(*args, **kwargs)
    return wrapper


def expire_missed():
    """Listings past their deadline leave availability automatically."""
    execute("UPDATE listings SET status = 'expired' WHERE status = 'available' AND deadline < ?", (now(),))



def require_shared_secret(env_name, header_name):
    """Small hackathon-demo gate. Use proper per-user accounts before public deployment."""
    expected = os.environ.get(env_name, "")
    if app.config.get("TESTING"):
        return None
    if not expected:
        return fail(f"Server setup required: configure {env_name} before using this action.", 503)
    supplied = request.headers.get(header_name, "")
    if not secrets.compare_digest(supplied, expected):
        return fail("You are not authorized to perform this action.", 401)
    return None


def validate_listing(data):
    """Return (clean_values, None) or (None, error_message)."""
    try:
        quantity = int(data.get("quantity", 0))
        datetime.fromisoformat(data["deadline"])
        lat, lng = float(data.get("lat") or 0), float(data.get("lng") or 0)
    except (KeyError, TypeError, ValueError):
        return None, "Enter a valid portion count and deadline."
    if quantity < 1 or not data.get("food"):
        return None, "Food name and at least 1 portion are required."
    if data["deadline"] < now():
        return None, "The pickup deadline is already past."
    if not data.get("prepared_at"):
        return None, "Preparation date and time are required."
    if data.get("food_type") not in {"vegetarian", "non_vegetarian", "vegan", "other"}:
        return None, "Choose a valid food type."
    if str(data.get("condition_confirmed", "")).lower() not in {"1", "true", "yes", "on"}:
        return None, "Confirm that the food is safe, fresh and handled hygienically."
    return (data["food"], quantity, data.get("provider"), data.get("location"),
            lat, lng, data.get("prepared_at"), data["deadline"], data.get("food_type"),
            data.get("allergens", "")[:300], data.get("storage", "")[:300]), None


# ---- AI helper: key stays on the server, with a tiny circuit breaker ----
ai_state = {"fails": 0, "open_until": 0.0}


def ask_ai(question):
    """Return the AI answer, or None so the caller can use the local FAQ bot."""
    key, model = os.environ.get("GEMINI_API_KEY"), os.environ.get("GEMINI_MODEL")
    if not key or not model or time.time() < ai_state["open_until"]:
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = {"system_instruction": {"parts": [{"text": "You are FoodLoop's help bot. Answer in two short "
                                                      "sentences about posting food, accepting pickups and deadlines."}]},
            "contents": [{"parts": [{"text": question}]}]}
    request_ = urllib.request.Request(url, json.dumps(body).encode(),
                                      {"Content-Type": "application/json", "x-goog-api-key": key})
    try:
        with urllib.request.urlopen(request_, timeout=5) as response:
            data = json.load(response)
        ai_state["fails"] = 0
        return data["candidates"][0]["content"]["parts"][0]["text"]
    except Exception:  # network error, timeout, bad JSON: any failure means "use the fallback"
        ai_state["fails"] += 1
        if ai_state["fails"] >= 5:  # 5 failures in a row: stop calling for 30 seconds
            ai_state.update(fails=0, open_until=time.time() + 30)
        return None


# ---- pages ----
for path, template in {"/": "index.html", "/provide": "provide.html", "/agency": "agency.html", "/admin": "admin.html"}.items():
    app.add_url_rule(path, template, lambda t=template: render_template(t))


# ---- API ----
@app.get("/healthz")
def healthz():
    connection().execute("SELECT 1")  # proves the database answers too
    return jsonify(ok=True)


@app.get("/api/agencies")
def list_agencies():
    return jsonify(select("SELECT * FROM agencies"))


@app.post("/api/agencies/<int:agency_id>/verify")  # guarded by the configured admin demo token
def verify_agency(agency_id):
    denied = require_shared_secret("FOODLOOP_ADMIN_TOKEN", "X-Admin-Token")
    if denied: return denied
    execute("UPDATE agencies SET verified = 1 WHERE id = ?", (agency_id,))
    return jsonify(ok=True)


@app.get("/api/listings")
def list_listings():
    expire_missed()
    status, q = request.args.get("status"), request.args.get("q", "").strip()
    limit, offset = int_arg("limit", 20, 1, 100), int_arg("offset", 0, 0, 10**6)
    conditions, args = [], []
    if status:
        conditions.append("l.status = ?")
        args.append(status)
    if q:
        conditions.append("(l.food LIKE ? OR l.provider LIKE ?)")
        args += [f"%{q}%", f"%{q}%"]
    where = " WHERE " + " AND ".join(conditions) if conditions else ""
    # Nearby discovery: distance filtering is applied only when the browser shares coordinates.
    near_lat, near_lng = request.args.get("lat"), request.args.get("lng")
    radius = min(100.0, max(0.1, float(request.args.get("radius_km", 10) or 10)))
    if near_lat is not None and near_lng is not None:
        try:
            near_lat, near_lng = float(near_lat), float(near_lng)
            candidates = select(f"{LISTING_SQL}{where} ORDER BY l.deadline", args)
            def km(row):
                if row["lat"] is None or row["lng"] is None or not row["lat"] or not row["lng"]:
                    return float("inf")
                a1, a2 = math.radians(near_lat), math.radians(row["lat"])
                da, dl = a2-a1, math.radians(row["lng"]-near_lng)
                h = math.sin(da/2)**2 + math.cos(a1)*math.cos(a2)*math.sin(dl/2)**2
                return 6371 * 2 * math.asin(math.sqrt(h))
            candidates = [r for r in candidates if km(r) <= radius]
            rows = candidates[offset:offset+limit+1]
        except (TypeError, ValueError):
            return fail("Invalid location coordinates.")
    else:
        rows = select(f"{LISTING_SQL}{where} ORDER BY l.deadline LIMIT ? OFFSET ?", (*args, limit + 1, offset))
    # Never expose the one-time handover code in public discovery results.
    for row in rows:
        row.pop("pickup_code", None)
    return jsonify(items=rows[:limit], next=offset + limit if len(rows) > limit else None)


@app.post("/api/listings")
@rate_limited
def create_listing():
    key = request.headers.get("Idempotency-Key")
    if key:  # same key twice (double click, retry) returns the first result instead of a duplicate
        seen = select("SELECT listing_id FROM idempotency WHERE key = ?", (key,))
        if seen:
            return jsonify(id=seen[0]["listing_id"]), 200
    values, error = validate_listing(payload())
    if error:
        return fail(error)
    image_path = None
    photo = request.files.get("photo")
    if photo and photo.filename:
        if photo.mimetype not in {"image/jpeg", "image/png", "image/webp"}:
            return fail("Upload a JPG, PNG or WebP image.")
        photo.stream.seek(0, os.SEEK_END)
        size = photo.stream.tell()
        photo.stream.seek(0)
        if size > 5 * 1024 * 1024:
            return fail("Photo must be 5 MB or smaller.")
        upload_dir = os.path.join(app.static_folder, "uploads")
        os.makedirs(upload_dir, exist_ok=True)
        ext = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}[photo.mimetype]
        filename = uuid.uuid4().hex + ext
        photo.save(os.path.join(upload_dir, filename))
        image_path = "uploads/" + filename
    pickup_code = f"{secrets.randbelow(900000) + 100000}"
    cursor = execute("""INSERT INTO listings
        (food, quantity, provider, location, lat, lng, prepared_at, deadline, image,
         food_type, allergens, storage, condition_confirmed, pickup_code)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,1,?)""", (*values[:8], image_path, *values[8:], pickup_code))
    if key:
        execute("INSERT INTO idempotency (key, listing_id) VALUES (?, ?)", (key, cursor.lastrowid))
    return jsonify(id=cursor.lastrowid, pickup_code=pickup_code,
                   message="Save this one-time pickup code and share it with the collecting agency."), 201


@app.post("/api/listings/<int:listing_id>/accept")
def accept_listing(listing_id):
    denied = require_shared_secret("FOODLOOP_AGENCY_PIN", "X-Agency-Pin")
    if denied: return denied
    expire_missed()
    agency = select("SELECT * FROM agencies WHERE id = ?", (payload().get("agency_id"),))
    if not agency or not agency[0]["verified"]:
        return fail("Only verified agencies can accept pickups.", 403)
    cursor = execute("UPDATE listings SET status = 'accepted', agency_id = ? WHERE id = ? AND status = 'available'",
                     (agency[0]["id"], listing_id))
    return jsonify(ok=True) if cursor.rowcount else fail("This listing is no longer available.", 409)


@app.post("/api/listings/<int:listing_id>/pickup")
def confirm_pickup(listing_id):
    denied = require_shared_secret("FOODLOOP_AGENCY_PIN", "X-Agency-Pin")
    if denied: return denied
    code = str(payload().get("pickup_code", ""))
    if not code:
        return fail("Enter the one-time pickup code provided by the food provider.", 400)
    cursor = execute("""UPDATE listings SET status = 'picked_up', picked_at = ?
                        WHERE id = ? AND status = 'accepted' AND agency_id = ? AND pickup_code = ?""",
                     (datetime.now().isoformat(), listing_id, payload().get("agency_id"), code))
    return jsonify(ok=True) if cursor.rowcount else fail("Only the accepting agency can confirm pickup.", 409)


@app.post("/api/listings/<int:listing_id>/cancel")
def cancel_acceptance(listing_id):
    denied = require_shared_secret("FOODLOOP_AGENCY_PIN", "X-Agency-Pin")
    if denied: return denied
    agency_id = payload().get("agency_id")
    cursor = execute("""UPDATE listings SET status='available', agency_id=NULL
                        WHERE id=? AND status='accepted' AND agency_id=?""",
                     (listing_id, agency_id))
    return jsonify(ok=True) if cursor.rowcount else fail("Only the accepting agency can cancel this claim.", 409)


@app.get("/api/admin/report")
def admin_report():
    denied = require_shared_secret("FOODLOOP_ADMIN_TOKEN", "X-Admin-Token")
    if denied: return denied
    expire_missed()
    totals = select("""SELECT COUNT(*) AS total,
        COALESCE(SUM(CASE WHEN status='picked_up' THEN quantity ELSE 0 END),0) AS portions_rescued,
        SUM(CASE WHEN status='available' THEN 1 ELSE 0 END) AS available,
        SUM(CASE WHEN status='accepted' THEN 1 ELSE 0 END) AS accepted,
        SUM(CASE WHEN status='expired' THEN 1 ELSE 0 END) AS expired,
        COALESCE(SUM(CASE WHEN status='accepted' THEN quantity ELSE 0 END),0) AS portions_pending,
        COALESCE(SUM(CASE WHEN status='expired' THEN quantity ELSE 0 END),0) AS portions_expired
        FROM listings""")[0]
    recent = select(f"{LISTING_SQL} ORDER BY l.id DESC LIMIT 10")
    return jsonify(totals=totals, recent=recent)


@app.get("/api/stats")
def stats():
    expire_missed()
    return jsonify(select("""
        SELECT COALESCE(SUM(CASE WHEN status = 'picked_up' THEN quantity END), 0) AS rescued,
               COUNT(CASE WHEN status = 'available' THEN 1 END) AS open
        FROM listings""")[0])  # "rescued" counts only confirmed pickups


@app.post("/api/chat")
@rate_limited
def chat():
    answer = ask_ai(payload().get("q", "")[:300])
    return jsonify(a=answer, fallback=answer is None)


init_db()

if __name__ == "__main__":
    ensure_demo_secrets()
    app.run(host="0.0.0.0", port=5000)
