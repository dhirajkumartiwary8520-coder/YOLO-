import importlib

import pytest


def make_client(monkeypatch, tmp_path, rate):
    monkeypatch.setenv("FOODLOOP_DB", str(tmp_path / "test.db"))
    monkeypatch.setenv("FOODLOOP_RATE", str(rate))
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
<<<<<<< HEAD
    for name in ("TURNSTILE_SITE_KEY", "TURNSTILE_SECRET_KEY"):
        monkeypatch.setenv(name, "")
    monkeypatch.setenv("FOODLOOP_TZ", "Asia/Kolkata")
    import app as appmod
    importlib.reload(appmod)
=======
    import app as appmod
    importlib.reload(appmod)  # fresh database and fresh rate-limit counters for every test
>>>>>>> origin/main
    appmod.app.config["TESTING"] = True
    return appmod.app.test_client()


@pytest.fixture()
def client(monkeypatch, tmp_path):
    return make_client(monkeypatch, tmp_path, 1000)


@pytest.fixture()
def strict_client(monkeypatch, tmp_path):
    return make_client(monkeypatch, tmp_path, 2)
