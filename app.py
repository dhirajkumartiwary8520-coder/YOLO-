import base64
import hashlib
import io
import json
import logging
import math
import os
import random
import secrets
import sqlite3
import time
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from flask import Flask, g, jsonify, render_template, request
from PIL import Image, ImageDraw, ImageFont

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_FILE = os.path.join(BASE_DIR, ".env")


def load_env_file(path=ENV_FILE):
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as file:
        for line in file:
            line = line.strip()
            if line == "" or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip("\"'")
            if value == "" or value.startswith("replace-with"):
                continue
            if key not in os.environ:
                os.environ[key] = value


def ensure_demo_secrets(path=ENV_FILE, announce=True):
    new_lines = ""
    if not os.environ.get("FOODLOOP_AGENCY_PIN"):
        pin = str(secrets.randbelow(1000000)).zfill(6)
        os.environ["FOODLOOP_AGENCY_PIN"] = pin
        new_lines += "FOODLOOP_AGENCY_PIN=" + pin + "\n"
    if not os.environ.get("FOODLOOP_ADMIN_TOKEN"):
        token = secrets.token_urlsafe(12)
        os.environ["FOODLOOP_ADMIN_TOKEN"] = token
        new_lines += "FOODLOOP_ADMIN_TOKEN=" + token + "\n"

    if new_lines:
        with open(path, "a", encoding="utf-8") as file:
            file.write("\n" + new_lines)

    if announce and os.environ.get("WERKZEUG_RUN_MAIN") != "true":
        print("\n  FoodLoop access codes (saved in .env):")
        print("    Agency PIN  :", os.environ["FOODLOOP_AGENCY_PIN"])
        print("    Admin token :", os.environ["FOODLOOP_ADMIN_TOKEN"])
        print()


load_env_file()

DB = os.environ.get("FOODLOOP_DB", os.path.join(BASE_DIR, "foodloop.db"))
RATE_PER_MINUTE = int(os.environ.get("FOODLOOP_RATE", "20"))
HTTPS = os.environ.get("FOODLOOP_HTTPS") == "1"

TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
APP_TZ_NAME = os.environ.get("FOODLOOP_TZ", "Asia/Kolkata")
APP_TZ = ZoneInfo(APP_TZ_NAME)

TURNSTILE_SITE_KEY = os.environ.get("TURNSTILE_SITE_KEY", "")
TURNSTILE_SECRET_KEY = os.environ.get("TURNSTILE_SECRET_KEY", "")
TURNSTILE_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"
CAPTCHA_SECONDS = 300
CAPTCHA_LETTERS = "ACDEFGHJKMNPQRTUVWXY34679"
MAX_PORTIONS = 100000

app = Flask(__name__)
app.config["GOOGLE_MAPS_API_KEY"] = os.environ.get("GOOGLE_MAPS_API_KEY", "")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = HTTPS
app.config["MAX_CONTENT_LENGTH"] = 6 * 1024 * 1024

try:
    from flask_compress import Compress
    app.config["COMPRESS_ALGORITHM"] = ["br", "gzip"]
    Compress(app)
except ImportError:
    pass


logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("foodloop")
log.setLevel(logging.INFO)


@app.before_request
def start_timer():
    g.start_time = time.perf_counter()
    g.request_id = uuid.uuid4().hex[:8]


@app.after_request
def finish_request(response):
    if request.path.startswith("/api/"):
        ms = round((time.perf_counter() - g.start_time) * 1000)
        log.info("%s %s %s %s %sms", g.request_id, request.method, request.path,
                 response.status_code, ms)

    response.headers["X-Request-ID"] = g.request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    if HTTPS:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


SCHEMA = """
CREATE TABLE IF NOT EXISTS agencies (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    verified INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS listings (
    id INTEGER PRIMARY KEY,
    food TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    provider TEXT,
    location TEXT,
    lat REAL,
    lng REAL,
    prepared_at TEXT,
    deadline TEXT NOT NULL,
    status TEXT DEFAULT 'available',
    agency_id INTEGER,
    picked_at TEXT,
    image TEXT,
    food_type TEXT DEFAULT 'vegetarian',
    allergens TEXT DEFAULT '',
    storage TEXT DEFAULT '',
    condition_confirmed INTEGER DEFAULT 0,
    pickup_code TEXT
);
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY,
    ref_id TEXT,
    listing_id INTEGER NOT NULL,
    agency_id INTEGER NOT NULL,
    portions INTEGER NOT NULL,
    contact_name TEXT,
    contact_phone TEXT,
    notes TEXT DEFAULT '',
    status TEXT DEFAULT 'placed',
    created_at TEXT,
    collected_at TEXT,
    pickup_ref TEXT
);
CREATE TABLE IF NOT EXISTS captchas (
    id TEXT PRIMARY KEY,
    answer_hash TEXT NOT NULL,
    expires REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS idempotency (key TEXT PRIMARY KEY, listing_id INTEGER);
CREATE INDEX IF NOT EXISTS idx_listings_status_deadline ON listings (status, deadline);
CREATE INDEX IF NOT EXISTS idx_listings_agency ON listings (agency_id);
CREATE INDEX IF NOT EXISTS idx_orders_listing ON orders (listing_id);
"""


def connection():
    if "db" not in g:
        g.db = sqlite3.connect(DB, timeout=5)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_connection(error):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def select(sql, values=()):
    rows = connection().execute(sql, values).fetchall()
    result = []
    for row in rows:
        result.append(dict(row))
    return result


def execute(sql, values=()):
    cursor = connection().execute(sql, values)
    connection().commit()
    return cursor


def new_ref(prefix):
    return prefix + "-" + secrets.token_hex(4).upper()


def set_ref(db, table, column, prefix, row_id):
    for attempt in range(10):
        ref = new_ref(prefix)
        try:
            db.execute(f"UPDATE {table} SET {column} = ? WHERE id = ?", (ref, row_id))
            return ref
        except sqlite3.IntegrityError:
            pass
    raise RuntimeError("Could not create a unique reference ID.")


def get_columns(db, table):
    columns = []
    for row in db.execute(f"PRAGMA table_info({table})"):
        columns.append(row[1])
    return columns


def backup_old_database():
    if not os.path.exists(DB):
        return
    db = sqlite3.connect(DB)
    columns = get_columns(db, "listings")
    if columns and "remaining" not in columns:
        backup_name = DB + ".backup-" + datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = sqlite3.connect(backup_name)
        db.backup(backup)
        backup.close()
    db.close()


def add_new_columns(db):
    new_columns = {
        "image": "TEXT",
        "food_type": "TEXT DEFAULT 'vegetarian'",
        "allergens": "TEXT DEFAULT ''",
        "storage": "TEXT DEFAULT ''",
        "condition_confirmed": "INTEGER DEFAULT 0",
        "pickup_code": "TEXT",
        "ref_id": "TEXT",
        "remaining": "INTEGER",
    }
    existing = get_columns(db, "listings")
    for name, column_type in new_columns.items():
        if name not in existing:
            db.execute(f"ALTER TABLE listings ADD COLUMN {name} {column_type}")

    if "ref_id" not in get_columns(db, "agencies"):
        db.execute("ALTER TABLE agencies ADD COLUMN ref_id TEXT")

    db.execute("CREATE UNIQUE INDEX IF NOT EXISTS uq_listings_ref_id ON listings (ref_id)")
    db.execute("CREATE UNIQUE INDEX IF NOT EXISTS uq_orders_ref_id ON orders (ref_id)")
    db.execute("CREATE UNIQUE INDEX IF NOT EXISTS uq_orders_pickup_ref ON orders (pickup_ref)")
    db.execute("CREATE UNIQUE INDEX IF NOT EXISTS uq_agencies_ref_id ON agencies (ref_id)")


def update_old_records(db):
    for column in ["deadline", "prepared_at", "picked_at"]:
        sql = f"SELECT id, {column} FROM listings WHERE {column} != '' AND {column} NOT LIKE '%Z'"
        for row_id, value in db.execute(sql).fetchall():
            try:
                db.execute(f"UPDATE listings SET {column} = ? WHERE id = ?", (to_utc(value), row_id))
            except ValueError:
                log.warning("Could not read the time of listing %s", row_id)

    old_claims = db.execute("""SELECT id, agency_id, quantity, status, picked_at FROM listings
        WHERE remaining IS NULL AND status IN ('accepted', 'picked_up')
        AND agency_id IS NOT NULL""").fetchall()
    for listing_id, agency_id, quantity, status, picked_at in old_claims:
        order_status = "placed"
        if status == "picked_up":
            order_status = "collected"
        cursor = db.execute("""INSERT INTO orders
            (listing_id, agency_id, portions, status, created_at, collected_at)
            VALUES (?, ?, ?, ?, ?, ?)""",
            (listing_id, agency_id, quantity, order_status, now(), picked_at))
        if order_status == "collected":
            set_ref(db, "orders", "pickup_ref", "PICK", cursor.lastrowid)

    db.execute("""UPDATE listings SET remaining = 0
        WHERE remaining IS NULL AND status IN ('accepted', 'picked_up')""")
    db.execute("UPDATE listings SET remaining = quantity WHERE remaining IS NULL")

    for table, prefix in [("listings", "FOOD"), ("orders", "ORD"), ("agencies", "AGY")]:
        for row in db.execute(f"SELECT id FROM {table} WHERE ref_id IS NULL").fetchall():
            set_ref(db, table, "ref_id", prefix, row[0])


def init_db():
    backup_old_database()
    db = sqlite3.connect(DB, timeout=10)
    try:
        db.executescript(SCHEMA)
        db.execute("BEGIN IMMEDIATE")
        add_new_columns(db)

        if db.execute("SELECT 1 FROM agencies").fetchone() is None:
            db.execute("INSERT INTO agencies (name, verified) VALUES ('City Community Kitchen', 1)")
            db.execute("INSERT INTO agencies (name, verified) VALUES ('Helping Hands', 1)")
            db.execute("INSERT INTO agencies (name, verified) VALUES ('New Volunteers (pending)', 0)")

        update_old_records(db)
        db.commit()
    finally:
        db.close()


def now():
    return datetime.now(timezone.utc).strftime(TIME_FORMAT)


def to_utc(value):
    moment = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=APP_TZ)
    return moment.astimezone(timezone.utc).strftime(TIME_FORMAT)


def error_response(message, code=400):
    return jsonify(error=message), code


def get_form_data():
    if request.is_json:
        return request.get_json(silent=True) or {}
    return request.form


def get_number(name, default, lowest, highest):
    try:
        number = int(request.args.get(name, default))
    except ValueError:
        number = default
    return max(lowest, min(highest, number))


request_times = {}


def too_many_requests(action):
    key = (action, request.remote_addr)
    current_time = time.time()

    recent = []
    for t in request_times.get(key, []):
        if current_time - t < 60:
            recent.append(t)
    request_times[key] = recent

    if len(recent) >= RATE_PER_MINUTE:
        return True
    recent.append(current_time)
    return False


def rate_limit_error():
    return error_response("Too many requests. Please wait a minute.", 429)


def check_secret(env_name, header_name):
    if app.config.get("TESTING"):
        return None
    expected = os.environ.get(env_name, "")
    if expected == "":
        return error_response(f"Server setup required: configure {env_name} before using this action.", 503)
    given = request.headers.get(header_name, "")
    if not secrets.compare_digest(given, expected):
        return error_response("You are not authorized to perform this action.", 401)
    return None


def check_agency_pin():
    return check_secret("FOODLOOP_AGENCY_PIN", "X-Agency-Pin")


def check_admin_token():
    return check_secret("FOODLOOP_ADMIN_TOKEN", "X-Admin-Token")


def expire_old_listings():
    execute("UPDATE listings SET status = 'expired' WHERE status = 'available' AND deadline <= ?",
            (now(),))


def update_listing_status(db, listing_id):
    listing = db.execute("SELECT remaining, deadline FROM listings WHERE id = ?",
                         (listing_id,)).fetchone()
    waiting = db.execute("SELECT 1 FROM orders WHERE listing_id = ? AND status = 'placed'",
                         (listing_id,)).fetchone()

    if listing["remaining"] > 0:
        if listing["deadline"] > now():
            status = "available"
        else:
            status = "expired"
    elif waiting:
        status = "accepted"
    else:
        status = "picked_up"

    db.execute("UPDATE listings SET status = ? WHERE id = ?", (status, listing_id))


def add_orders_to_listings(listings):
    for listing in listings:
        listing.pop("pickup_code", None)
        listing["orders"] = select("""SELECT orders.id, orders.ref_id, orders.agency_id,
            agencies.name AS agency, orders.portions, orders.status, orders.pickup_ref
            FROM orders LEFT JOIN agencies ON agencies.id = orders.agency_id
            WHERE orders.listing_id = ? AND orders.status != 'cancelled'
            ORDER BY orders.id""", (listing["id"],))
    return listings


def use_turnstile():
    return TURNSTILE_SITE_KEY != "" and TURNSTILE_SECRET_KEY != ""


def new_captcha_text():
    text = ""
    for i in range(5):
        text += secrets.choice(CAPTCHA_LETTERS)
    return text


def hash_answer(captcha_id, answer):
    value = captcha_id + ":" + answer.strip().upper()
    return hashlib.sha256(value.encode()).hexdigest()


def make_captcha_image(text):
    image = Image.new("RGB", (220, 72), "#F7F6EF")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=40)

    x = 8
    for letter in text:
        letter_image = Image.new("RGBA", (48, 60), (0, 0, 0, 0))
        ImageDraw.Draw(letter_image).text((8, 6), letter, font=font, fill="#20242B")
        letter_image = letter_image.rotate(random.uniform(-25, 25), resample=Image.BICUBIC)
        image.paste(letter_image, (x, random.randint(2, 12)), letter_image)
        x += 41

    for i in range(5):
        start = (random.randint(0, 220), random.randint(0, 72))
        end = (random.randint(0, 220), random.randint(0, 72))
        draw.line([start, end], fill="#174D38", width=1)
    for i in range(250):
        draw.point((random.randint(0, 219), random.randint(0, 71)), fill="#174D38")

    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()


def check_turnstile(data):
    token = str(data.get("captcha_token", ""))
    if token == "" or len(token) > 2048:
        return error_response("Complete the CAPTCHA before placing the order.")

    body = urllib.parse.urlencode({
        "secret": TURNSTILE_SECRET_KEY,
        "response": token,
        "remoteip": request.remote_addr or "",
    }).encode()
    try:
        with urllib.request.urlopen(TURNSTILE_URL, body, timeout=6) as response:
            result = json.load(response)
    except Exception:
        return error_response("CAPTCHA service is unreachable. Please try again shortly.", 503)

    if result.get("success") is not True:
        return error_response("CAPTCHA check failed or expired. Please complete the new one.")
    return None


def check_image_captcha(data):
    captcha_id = str(data.get("captcha_id", ""))
    answer = str(data.get("captcha_answer", ""))
    if captcha_id == "" or answer.strip() == "":
        return error_response("Complete the CAPTCHA before placing the order.")

    wrong = "CAPTCHA check failed or expired. Please complete the new one."
    rows = select("SELECT answer_hash, expires FROM captchas WHERE id = ?", (captcha_id,))

    deleted = execute("DELETE FROM captchas WHERE id = ?", (captcha_id,)).rowcount
    if deleted == 0:
        return error_response(wrong)
    if rows[0]["expires"] < time.time():
        return error_response(wrong)
    if rows[0]["answer_hash"] != hash_answer(captcha_id, answer):
        return error_response(wrong)
    return None


def check_captcha(data):
    if use_turnstile():
        return check_turnstile(data)
    return check_image_captcha(data)


ai_failures = 0
ai_paused_until = 0


def ask_ai(question):
    global ai_failures, ai_paused_until
    key = os.environ.get("GEMINI_API_KEY")
    model = os.environ.get("GEMINI_MODEL")
    if not key or not model or time.time() < ai_paused_until:
        return None

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    prompt = ("You are FoodLoop's help bot. Answer in two short sentences about "
              "posting food, ordering pickups and deadlines.")
    body = {
        "system_instruction": {"parts": [{"text": prompt}]},
        "contents": [{"parts": [{"text": question}]}],
    }
    headers = {"Content-Type": "application/json", "x-goog-api-key": key}
    ai_request = urllib.request.Request(url, json.dumps(body).encode(), headers)

    try:
        with urllib.request.urlopen(ai_request, timeout=5) as response:
            data = json.load(response)
        ai_failures = 0
        return data["candidates"][0]["content"]["parts"][0]["text"]
    except Exception:
        ai_failures += 1
        if ai_failures >= 5:
            ai_failures = 0
            ai_paused_until = time.time() + 30
        return None


@app.context_processor
def page_settings():
    site_key = ""
    if use_turnstile():
        site_key = TURNSTILE_SITE_KEY
    return {
        "app_tz": APP_TZ_NAME,
        "tz_label": datetime.now(APP_TZ).tzname(),
        "turnstile_site_key": site_key,
    }


@app.route("/")
def home_page():
    return render_template("index.html")


@app.route("/provide")
def provide_page():
    return render_template("provide.html")


@app.route("/agency")
def agency_page():
    return render_template("agency.html")


@app.route("/admin")
def admin_page():
    return render_template("admin.html")


@app.get("/healthz")
def health_check():
    connection().execute("SELECT 1")
    return jsonify(ok=True)


@app.get("/api/agencies")
def list_agencies():
    return jsonify(select("SELECT * FROM agencies"))


@app.post("/api/agencies/<int:agency_id>/verify")
def verify_agency(agency_id):
    error = check_admin_token()
    if error:
        return error
    execute("UPDATE agencies SET verified = 1 WHERE id = ?", (agency_id,))
    return jsonify(ok=True)


def distance_km(lat1, lng1, lat2, lng2):
    a1 = math.radians(lat1)
    a2 = math.radians(lat2)
    dlat = a2 - a1
    dlng = math.radians(lng2 - lng1)
    h = math.sin(dlat / 2) ** 2 + math.cos(a1) * math.cos(a2) * math.sin(dlng / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


@app.get("/api/listings")
def list_listings():
    expire_old_listings()
    status = request.args.get("status")
    search = request.args.get("q", "").strip()
    limit = get_number("limit", 20, 1, 100)
    offset = get_number("offset", 0, 0, 1000000)

    sql = "SELECT * FROM listings WHERE 1 = 1"
    values = []
    if status:
        sql += " AND status = ?"
        values.append(status)
    if search:
        sql += " AND (food LIKE ? OR provider LIKE ?)"
        values.append("%" + search + "%")
        values.append("%" + search + "%")
    sql += " ORDER BY deadline"
    rows = select(sql, values)

    lat = request.args.get("lat")
    lng = request.args.get("lng")
    if lat is not None and lng is not None:
        try:
            lat = float(lat)
            lng = float(lng)
        except ValueError:
            return error_response("Invalid location coordinates.")
        try:
            radius = float(request.args.get("radius_km", 10))
        except ValueError:
            radius = 10
        radius = min(100, max(0.1, radius))

        nearby = []
        for row in rows:
            if row["lat"] and row["lng"]:
                if distance_km(lat, lng, row["lat"], row["lng"]) <= radius:
                    nearby.append(row)
        rows = nearby

    next_offset = None
    if len(rows) > offset + limit:
        next_offset = offset + limit
    page = rows[offset:offset + limit]
    return jsonify(items=add_orders_to_listings(page), next=next_offset, server_now=now())


def check_listing_form(data):
    try:
        quantity = int(data.get("quantity", 0))
        deadline = to_utc(data["deadline"])
        prepared_at = None
        if data.get("prepared_at"):
            prepared_at = to_utc(data["prepared_at"])
        lat = float(data.get("lat") or 0)
        lng = float(data.get("lng") or 0)
    except (KeyError, TypeError, ValueError):
        return None, "Enter a valid portion count and deadline."

    if quantity < 1 or not data.get("food"):
        return None, "Food name and at least 1 portion are required."
    if quantity > MAX_PORTIONS:
        return None, f"Portions cannot be more than {MAX_PORTIONS}."
    if deadline <= now():
        return None, "The pickup deadline is already past."
    if prepared_at is None:
        return None, "Preparation date and time are required."
    if data.get("food_type") not in ["vegetarian", "non_vegetarian", "vegan", "other"]:
        return None, "Choose a valid food type."
    confirmed = str(data.get("condition_confirmed", "")).lower()
    if confirmed not in ["1", "true", "yes", "on"]:
        return None, "Confirm that the food is safe, fresh and handled hygienically."

    values = {
        "food": data["food"],
        "quantity": quantity,
        "provider": data.get("provider"),
        "location": data.get("location"),
        "lat": lat,
        "lng": lng,
        "prepared_at": prepared_at,
        "deadline": deadline,
        "food_type": data.get("food_type"),
        "allergens": data.get("allergens", "")[:300],
        "storage": data.get("storage", "")[:300],
    }
    return values, None


def save_photo(photo):
    extensions = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
    if photo.mimetype not in extensions:
        return None, "Upload a JPG, PNG or WebP image."

    photo.stream.seek(0, os.SEEK_END)
    size = photo.stream.tell()
    photo.stream.seek(0)
    if size > 5 * 1024 * 1024:
        return None, "Photo must be 5 MB or smaller."

    upload_folder = os.path.join(app.static_folder, "uploads")
    os.makedirs(upload_folder, exist_ok=True)
    filename = uuid.uuid4().hex + extensions[photo.mimetype]
    photo.save(os.path.join(upload_folder, filename))
    return "uploads/" + filename, None


@app.post("/api/listings")
def create_listing():
    if too_many_requests("create_listing"):
        return rate_limit_error()

    key = request.headers.get("Idempotency-Key")
    if key:
        old = select("""SELECT listings.id, listings.ref_id FROM idempotency
            JOIN listings ON listings.id = idempotency.listing_id
            WHERE idempotency.key = ?""", (key,))
        if old:
            return jsonify(old[0]), 200

    values, message = check_listing_form(get_form_data())
    if message:
        return error_response(message)

    image_path = None
    photo = request.files.get("photo")
    if photo and photo.filename:
        image_path, message = save_photo(photo)
        if message:
            return error_response(message)
    values["image"] = image_path
    values["remaining"] = values["quantity"]

    db = connection()
    cursor = db.execute("""INSERT INTO listings
        (food, quantity, provider, location, lat, lng, prepared_at, deadline,
         food_type, allergens, storage, image, remaining, condition_confirmed)
        VALUES (:food, :quantity, :provider, :location, :lat, :lng, :prepared_at, :deadline,
                :food_type, :allergens, :storage, :image, :remaining, 1)""", values)
    listing_id = cursor.lastrowid
    ref_id = set_ref(db, "listings", "ref_id", "FOOD", listing_id)
    if key:
        db.execute("INSERT INTO idempotency (key, listing_id) VALUES (?, ?)", (key, listing_id))
    db.commit()
    return jsonify(id=listing_id, ref_id=ref_id), 201


@app.get("/api/captcha")
def get_captcha():
    if too_many_requests("captcha"):
        return rate_limit_error()
    if use_turnstile():
        return error_response("This server uses Cloudflare Turnstile.", 404)

    captcha_id = secrets.token_urlsafe(16)
    text = new_captcha_text()
    execute("DELETE FROM captchas WHERE expires < ?", (time.time(),))
    execute("INSERT INTO captchas VALUES (?, ?, ?)",
            (captcha_id, hash_answer(captcha_id, text), time.time() + CAPTCHA_SECONDS))

    response = jsonify(id=captcha_id, image=make_captcha_image(text))
    response.headers["Cache-Control"] = "no-store"
    return response


@app.post("/api/listings/<int:listing_id>/orders")
def place_order(listing_id):
    if too_many_requests("order"):
        return rate_limit_error()
    error = check_agency_pin()
    if error:
        return error
    expire_old_listings()
    data = get_form_data()

    agencies = select("SELECT * FROM agencies WHERE id = ?", (data.get("agency_id"),))
    if not agencies or not agencies[0]["verified"]:
        return error_response("Only verified agencies can order food.", 403)
    agency = agencies[0]

    try:
        portions = int(str(data.get("portions", "")))
    except ValueError:
        return error_response("Enter a whole number of portions.")
    if portions < 1 or portions > MAX_PORTIONS:
        return error_response("Order at least 1 portion.")

    name = str(data.get("contact_name", "")).strip()[:80]
    if name == "":
        return error_response("Enter the name of the person collecting.")

    phone = str(data.get("contact_phone", "")).strip()[:20]
    digits = 0
    for character in phone:
        if character not in "0123456789+-() ":
            return error_response("Enter a valid contact phone number.")
        if character.isdigit():
            digits += 1
    if digits < 7 or digits > 15:
        return error_response("Enter a valid contact phone number.")
    notes = str(data.get("notes", "")).strip()[:300]

    listings = select("SELECT * FROM listings WHERE id = ?", (listing_id,))
    if not listings:
        return error_response("Listing not found.", 404)
    listing = listings[0]
    if listing["deadline"] <= now():
        return error_response("EXPIRED - This food listing is no longer available.", 410)

    error = check_captcha(data)
    if error:
        return error

    db = connection()
    cursor = db.execute("""UPDATE listings SET remaining = remaining - ?
        WHERE id = ? AND status = 'available' AND remaining >= ? AND deadline > ?""",
        (portions, listing_id, portions, now()))
    if cursor.rowcount == 0:
        db.rollback()
        latest = select("SELECT remaining, status FROM listings WHERE id = ?", (listing_id,))[0]
        if latest["status"] == "available":
            return error_response(f"Only {latest['remaining']} portions are left.", 409)
        return error_response("This listing is no longer available.", 409)

    cursor = db.execute("""INSERT INTO orders
        (listing_id, agency_id, portions, contact_name, contact_phone, notes, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (listing_id, agency["id"], portions, name, phone, notes, now()))
    order_id = cursor.lastrowid
    ref_id = set_ref(db, "orders", "ref_id", "ORD", order_id)
    update_listing_status(db, listing_id)
    db.commit()

    return jsonify(id=order_id, ref_id=ref_id, listing_ref=listing["ref_id"], food=listing["food"],
                   portions=portions, agency=agency["name"], agency_ref=agency["ref_id"]), 201


@app.post("/api/orders/<int:order_id>/pickup")
def confirm_pickup(order_id):
    error = check_agency_pin()
    if error:
        return error

    db = connection()
    agency_id = get_form_data().get("agency_id")
    cursor = db.execute("""UPDATE orders SET status = 'collected', collected_at = ?
        WHERE id = ? AND status = 'placed' AND agency_id = ?""", (now(), order_id, agency_id))
    if cursor.rowcount == 0:
        db.rollback()
        return error_response("Only the ordering agency can confirm this pickup, once.", 409)

    pickup_ref = set_ref(db, "orders", "pickup_ref", "PICK", order_id)
    order = select("SELECT listing_id FROM orders WHERE id = ?", (order_id,))[0]
    update_listing_status(db, order["listing_id"])
    db.commit()
    return jsonify(ok=True, pickup_ref=pickup_ref)


@app.post("/api/orders/<int:order_id>/cancel")
def cancel_order(order_id):
    error = check_agency_pin()
    if error:
        return error

    db = connection()
    agency_id = get_form_data().get("agency_id")
    cursor = db.execute("""UPDATE orders SET status = 'cancelled'
        WHERE id = ? AND status = 'placed' AND agency_id = ?""", (order_id, agency_id))
    if cursor.rowcount == 0:
        db.rollback()
        return error_response("Only the ordering agency can cancel this order.", 409)

    order = select("SELECT listing_id, portions FROM orders WHERE id = ?", (order_id,))[0]
    db.execute("UPDATE listings SET remaining = remaining + ? WHERE id = ?",
               (order["portions"], order["listing_id"]))
    update_listing_status(db, order["listing_id"])
    db.commit()
    return jsonify(ok=True)


def count(sql):
    return select(sql)[0]["total"]


@app.get("/api/admin/report")
def admin_report():
    error = check_admin_token()
    if error:
        return error
    expire_old_listings()

    totals = {
        "total": count("SELECT COUNT(*) AS total FROM listings"),
        "available": count("SELECT COUNT(*) AS total FROM listings WHERE status = 'available'"),
        "accepted": count("SELECT COUNT(*) AS total FROM listings WHERE status = 'accepted'"),
        "expired": count("SELECT COUNT(*) AS total FROM listings WHERE status = 'expired'"),
        "portions_rescued": count("SELECT COALESCE(SUM(portions), 0) AS total FROM orders WHERE status = 'collected'"),
        "portions_pending": count("SELECT COALESCE(SUM(portions), 0) AS total FROM orders WHERE status = 'placed'"),
        "portions_expired": count("SELECT COALESCE(SUM(remaining), 0) AS total FROM listings WHERE status = 'expired'"),
    }
    recent = select("SELECT * FROM listings ORDER BY id DESC LIMIT 10")
    return jsonify(totals=totals, recent=add_orders_to_listings(recent))


@app.get("/api/stats")
def stats():
    expire_old_listings()
    rescued = count("SELECT COALESCE(SUM(portions), 0) AS total FROM orders WHERE status = 'collected'")
    open_listings = count("SELECT COUNT(*) AS total FROM listings WHERE status = 'available'")
    return jsonify(rescued=rescued, open=open_listings)


@app.post("/api/chat")
def chat():
    if too_many_requests("chat"):
        return rate_limit_error()
    question = get_form_data().get("q", "")[:300]
    answer = ask_ai(question)
    return jsonify(a=answer, fallback=answer is None)


init_db()

if __name__ == "__main__":
    ensure_demo_secrets()
    app.run(host="0.0.0.0", port=5000)
