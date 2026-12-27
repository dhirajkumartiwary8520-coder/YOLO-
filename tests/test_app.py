"""Integration tests. Run: pytest"""
import os
import tempfile

FUTURE = "2999-01-01T10:00"


def post(c, food="Rice", deadline=FUTURE, headers=None):
    return c.post("/api/listings", json={"food": food, "quantity": 10, "deadline": deadline,
        "prepared_at": "2026-12-26T10:00", "food_type": "vegetarian",
        "allergens": "None known", "storage": "Keep covered", "condition_confirmed": True}, headers=headers)


def accept(c, lid, agency):
    return c.post(f"/api/listings/{lid}/accept", json={"agency_id": agency})


def test_full_flow_and_honest_stats(client):
    created = post(client).get_json()
    lid, code = created["id"], created["pickup_code"]
    assert accept(client, lid, 1).status_code == 200
    assert client.get("/api/stats").get_json()["rescued"] == 0
    public_item = client.get("/api/listings").get_json()["items"][0]
    assert "pickup_code" not in public_item
    assert client.post(f"/api/listings/{lid}/pickup", json={"agency_id": 1, "pickup_code": code}).status_code == 200
    assert client.get("/api/stats").get_json()["rescued"] == 10


def test_past_deadline_rejected(client):
    assert post(client, deadline="2000-01-01T10:00").status_code == 400


def test_unverified_agency_blocked(client):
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
