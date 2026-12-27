<<<<<<< HEAD
import io
import json
import os
import re
import sqlite3
import tempfile

import pytest

=======
"""Integration tests. Run: pytest"""
import os
import tempfile

>>>>>>> origin/main
FUTURE = "2999-01-01T10:00"


def post(c, food="Rice", deadline=FUTURE, headers=None):
    return c.post("/api/listings", json={"food": food, "quantity": 10, "deadline": deadline,
        "prepared_at": "2026-12-26T10:00", "food_type": "vegetarian",
        "allergens": "None known", "storage": "Keep covered", "condition_confirmed": True}, headers=headers)


<<<<<<< HEAD
def solve(c, monkeypatch, text="AB3CD"):
    import app as appmod
    monkeypatch.setattr(appmod, "new_captcha_text", lambda: text)
    return c.get("/api/captcha").get_json()["id"]


def order(c, lid, agency=1, portions=10, headers=None, **extra):
    with pytest.MonkeyPatch.context() as mp:
        body = {"agency_id": agency, "portions": portions, "contact_name": "Asha",
                "contact_phone": "9876543210", "captcha_id": solve(c, mp), "captcha_answer": "AB3CD", **extra}
    return c.post(f"/api/listings/{lid}/orders", json=body, headers=headers)


def listing(c, lid):
    return next(i for i in c.get("/api/listings?limit=100").get_json()["items"] if i["id"] == lid)


def sql(query, args=()):
    import app as appmod
    db = sqlite3.connect(appmod.DB)
    with db:
        rows = db.execute(query, args).fetchall()
    db.close()
    return rows
=======
def accept(c, lid, agency):
    return c.post(f"/api/listings/{lid}/accept", json={"agency_id": agency})
>>>>>>> origin/main


def test_full_flow_and_honest_stats(client):
    created = post(client).get_json()
<<<<<<< HEAD
    lid = created["id"]
    assert re.fullmatch(r"FOOD-[0-9A-F]{8}", created["ref_id"]) and "pickup_code" not in created
    placed = order(client, lid, portions=4).get_json()
    assert re.fullmatch(r"ORD-[0-9A-F]{8}", placed["ref_id"])
    assert listing(client, lid)["remaining"] == 6
    assert client.get("/api/stats").get_json()["rescued"] == 0
    assert "contact_phone" not in str(client.get("/api/listings").get_json())
    done = client.post(f"/api/orders/{placed['id']}/pickup", json={"agency_id": 1})
    assert re.fullmatch(r"PICK-[0-9A-F]{8}", done.get_json()["pickup_ref"])
    assert client.get("/api/stats").get_json()["rescued"] == 4
    assert client.post(f"/api/orders/{placed['id']}/pickup", json={"agency_id": 1}).status_code == 409
=======
    lid, code = created["id"], created["pickup_code"]
    assert accept(client, lid, 1).status_code == 200
    assert client.get("/api/stats").get_json()["rescued"] == 0
    public_item = client.get("/api/listings").get_json()["items"][0]
    assert "pickup_code" not in public_item
    assert client.post(f"/api/listings/{lid}/pickup", json={"agency_id": 1, "pickup_code": code}).status_code == 200
    assert client.get("/api/stats").get_json()["rescued"] == 10
>>>>>>> origin/main


def test_past_deadline_rejected(client):
    assert post(client, deadline="2000-01-01T10:00").status_code == 400


def test_unverified_agency_blocked(client):
<<<<<<< HEAD
    assert order(client, post(client).get_json()["id"], agency=3).status_code == 403


def test_cannot_over_order(client):
    lid = post(client).get_json()["id"]
    assert order(client, lid, portions=11).status_code == 409
    assert order(client, lid).status_code == 201
    assert listing(client, lid)["status"] == "accepted"
    assert order(client, lid, agency=2, portions=1).status_code == 409


def test_cancel_returns_portions_and_only_owner_can_act(client):
    lid = post(client).get_json()["id"]
    oid = order(client, lid).get_json()["id"]
    for action in ("pickup", "cancel"):
        assert client.post(f"/api/orders/{oid}/{action}", json={"agency_id": 2}).status_code == 409
    assert client.post(f"/api/orders/{oid}/cancel", json={"agency_id": 1}).status_code == 200
    assert listing(client, lid)["remaining"] == 10 and listing(client, lid)["status"] == "available"


@pytest.mark.parametrize("bad", [{"captcha_answer": "ZZZZZ"}, {"captcha_answer": ""},
                                 {"captcha_id": ""}, {"captcha_id": "made-up"}])
def test_invalid_captcha_blocks_order(client, bad):
    lid = post(client).get_json()["id"]
    assert order(client, lid, **bad).status_code == 400
    assert listing(client, lid)["remaining"] == 10 and sql("SELECT COUNT(*) FROM orders") == [(0,)]


def test_captcha_is_single_use_and_expires(client, monkeypatch):
    lid = post(client).get_json()["id"]
    used = solve(client, monkeypatch)
    assert order(client, lid, portions=1, captcha_id=used).status_code == 201
    assert order(client, lid, portions=1, captcha_id=used).status_code == 400
    old = solve(client, monkeypatch)
    sql("UPDATE captchas SET expires = 0")
    assert order(client, lid, portions=1, captcha_id=old).status_code == 400


def test_posting_food_needs_no_captcha(client):
    assert post(client).status_code == 201


@pytest.mark.parametrize("success,status", [(True, 201), (False, 400), (None, 503)])
def test_turnstile_is_verified_on_server(client, monkeypatch, success, status):
    import app as appmod
    lid = post(client).get_json()["id"]

    def fake(url, body, timeout):
        assert url == appmod.TURNSTILE_URL and b"secret=s3cret" in body
        if success is None:
            raise OSError("offline")
        return io.BytesIO(json.dumps({"success": success}).encode())
    monkeypatch.setattr(appmod, "TURNSTILE_SITE_KEY", "public")
    monkeypatch.setattr(appmod, "TURNSTILE_SECRET_KEY", "s3cret")
    monkeypatch.setattr(appmod.urllib.request, "urlopen", fake)
    response = client.post(f"/api/listings/{lid}/orders", json={"agency_id": 1, "portions": 1,
        "contact_name": "Asha", "contact_phone": "9876543210", "captcha_token": "tok"})
    assert response.status_code == status
    assert "s3cret" not in client.get("/agency").get_data(as_text=True)


def test_expired_listing_cannot_be_ordered(client):
    lid = post(client).get_json()["id"]
    sql("UPDATE listings SET deadline = '2000-01-01T00:00:00Z'")
    assert order(client, lid).status_code == 410
    assert listing(client, lid)["status"] == "expired"


def test_form_time_is_read_in_app_timezone(client):
    lid = post(client, deadline="2999-01-01T20:30").get_json()["id"]
    assert listing(client, lid)["deadline"] == "2999-01-01T15:00:00Z"


def test_reference_ids_are_unique(client, monkeypatch):
    import app as appmod
    values = iter(["FOOD-AAAAAAAA", "FOOD-AAAAAAAA", "FOOD-BBBBBBBB"])
    monkeypatch.setattr(appmod, "new_ref", lambda prefix: next(values))
    assert [post(client).get_json()["ref_id"] for _ in range(2)] == ["FOOD-AAAAAAAA", "FOOD-BBBBBBBB"]


def test_old_database_is_migrated_without_losing_records(client, tmp_path, monkeypatch):
    import app as appmod
    path = str(tmp_path / "old.db")
    db = sqlite3.connect(path)
    db.executescript("""
        CREATE TABLE agencies (id INTEGER PRIMARY KEY, name TEXT NOT NULL, verified INTEGER DEFAULT 0);
        CREATE TABLE listings (id INTEGER PRIMARY KEY, food TEXT NOT NULL, quantity INTEGER NOT NULL,
            provider TEXT, location TEXT, lat REAL, lng REAL, prepared_at TEXT, deadline TEXT NOT NULL,
            status TEXT DEFAULT 'available', agency_id INTEGER, picked_at TEXT, pickup_code TEXT);
        INSERT INTO agencies VALUES (1, 'Old Kitchen', 1);
        INSERT INTO listings (food, quantity, deadline, status, agency_id, pickup_code) VALUES
            ('Open', 5, '2999-01-01T20:30', 'available', NULL, '111111'),
            ('Claimed', 7, '2999-01-01T20:30', 'accepted', 1, '222222'),
            ('Done', 9, '2000-01-01T10:00', 'picked_up', 1, '333333');
    """)
    db.close()
    monkeypatch.setattr(appmod, "DB", path)
    appmod.init_db()
    appmod.init_db()
    assert sql("SELECT food, quantity, remaining, pickup_code FROM listings") == [
        ("Open", 5, 5, "111111"), ("Claimed", 7, 0, "222222"), ("Done", 9, 0, "333333")]
    assert sql("SELECT portions, status FROM orders") == [(7, "placed"), (9, "collected")]
    assert sql("SELECT deadline FROM listings WHERE id = 1") == [("2999-01-01T15:00:00Z",)]
    assert all(r[0] for r in sql("SELECT ref_id FROM listings UNION ALL SELECT ref_id FROM orders "
                                 "UNION ALL SELECT ref_id FROM agencies"))
    assert len(list(tmp_path.glob("old.db.backup-*"))) == 1


def test_pages_and_static_files_load(client):
    for page in ("/", "/provide", "/agency", "/admin"):
        html = client.get(page).get_data(as_text=True)
        assets = re.findall(r'(?:href|src)="(/static/[^"]+)"', html)
        assert "/static/style.css" in assets
        for asset in assets:
            assert client.get(asset).status_code == 200, asset
=======
    assert accept(client, post(client).get_json()["id"], 3).status_code == 403


def test_double_accept_blocked(client):
    lid = post(client).get_json()["id"]
    assert accept(client, lid, 1).status_code == 200
    assert accept(client, lid, 2).status_code == 409


def test_wrong_agency_cannot_confirm_pickup(client):
    created = post(client).get_json()
    lid, code = created["id"], created["pickup_code"]
    accept(client, lid, 1)
    assert client.post(f"/api/listings/{lid}/pickup", json={"agency_id": 2, "pickup_code": code}).status_code == 409
>>>>>>> origin/main


def test_pagination(client):
    for i in range(25):
        post(client, f"Food {i}")
    first = client.get("/api/listings?limit=10").get_json()
    assert len(first["items"]) == 10 and first["next"] == 10
    last = client.get("/api/listings?limit=10&offset=20").get_json()
    assert len(last["items"]) == 5 and last["next"] is None


def test_search(client):
    post(client, "Veg biryani")
    post(client, "Pasta")
    items = client.get("/api/listings?q=biry").get_json()["items"]
    assert [i["food"] for i in items] == ["Veg biryani"]


def test_idempotency_key_prevents_duplicates(client):
    headers = {"Idempotency-Key": "abc-123"}
    first = post(client, headers=headers).get_json()["id"]
    second = post(client, headers=headers).get_json()["id"]
    assert first == second
    assert len(client.get("/api/listings").get_json()["items"]) == 1


def test_rate_limit(strict_client):
    assert [post(strict_client).status_code for _ in range(4)] == [201, 201, 429, 429]


def test_healthz_and_security_headers(client):
    r = client.get("/healthz")
    assert r.status_code == 200 and r.headers["X-Content-Type-Options"] == "nosniff"


def test_chat_falls_back_without_key(client):
    reply = client.post("/api/chat", json={"q": "hi"}).get_json()
    assert reply["fallback"] is True and reply["a"] is None


def test_food_safety_confirmation_required(client):
    response = client.post('/api/listings', json={
        'food': 'Rice', 'quantity': 5, 'deadline': FUTURE,
        'prepared_at': '2026-12-26T10:00', 'food_type': 'vegetarian'
    })
    assert response.status_code == 400
    assert 'safe' in response.get_json()['error'].lower()


<<<<<<< HEAD
def test_agency_pin_is_enforced_outside_test_mode(client, monkeypatch):
    client.application.config["TESTING"] = False
    monkeypatch.setenv("FOODLOOP_AGENCY_PIN", "246810")
    lid = post(client).get_json()["id"]
    assert order(client, lid).status_code == 401
    assert order(client, lid, headers={"X-Agency-Pin": "246810"}).status_code == 201
=======
def test_agency_pin_is_enforced_outside_test_mode(client):
    client.application.config["TESTING"] = False  # real mode: the PIN gate is active
    os.environ["FOODLOOP_AGENCY_PIN"] = "246810"
    try:
        lid = post(client).get_json()["id"]
        assert accept(client, lid, 1).status_code == 401
        ok = client.post(f"/api/listings/{lid}/accept", json={"agency_id": 1}, headers={"X-Agency-Pin": "246810"})
        assert ok.status_code == 200
    finally:
        os.environ.pop("FOODLOOP_AGENCY_PIN", None)
>>>>>>> origin/main


def test_env_file_is_loaded_and_placeholders_ignored(client):
    import app as appmod
    keys = ("A_TEST_KEY", "B_TEST_KEY", "C_TEST_KEY")
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, ".env")
        with open(path, "w") as f:
            f.write("A_TEST_KEY=hello\nB_TEST_KEY=\nC_TEST_KEY=replace-with-something\n")
        for key in keys:
            os.environ.pop(key, None)
        appmod.load_env_file(path)
        assert os.environ.get("A_TEST_KEY") == "hello"
        assert "B_TEST_KEY" not in os.environ and "C_TEST_KEY" not in os.environ
    for key in keys:
        os.environ.pop(key, None)


def test_demo_secrets_are_generated_and_saved(client):
    import app as appmod
    names = ("FOODLOOP_AGENCY_PIN", "FOODLOOP_ADMIN_TOKEN")
    for name in names:
        os.environ.pop(name, None)
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, ".env")
        appmod.ensure_demo_secrets(path, announce=False)
        pin = os.environ["FOODLOOP_AGENCY_PIN"]
        assert len(pin) == 6 and pin.isdigit() and len(os.environ["FOODLOOP_ADMIN_TOKEN"]) >= 12
        saved = open(path).read()
        assert f"FOODLOOP_AGENCY_PIN={pin}" in saved
    for name in names:
        os.environ.pop(name, None)
