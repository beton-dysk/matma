import os
import stat

import pytest
from conftest import PASSWORD

from app.auth import SESSION_COOKIE, LoginThrottle, load_secret_key
from app.main import LOGIN_DISABLED

TUTOR_PAGES = ["/", "/uczniowie", "/generator", "/zestawy", "/pomoc"]


def login(client, password, headers=None):
    return client.post("/login", data={"password": password}, headers=headers)


@pytest.mark.parametrize("path", TUTOR_PAGES)
def test_tutor_pages_require_login(client, path):
    response = client.get(path)
    assert response.status_code == 303
    assert response.headers["location"] == "/login"


@pytest.mark.parametrize("path", TUTOR_PAGES)
def test_htmx_requests_get_hx_redirect(client, path):
    response = client.get(path, headers={"HX-Request": "true"})
    assert response.status_code == 401
    assert response.headers["HX-Redirect"] == "/login"


@pytest.mark.parametrize(
    "path", [p for p in TUTOR_PAGES[1:] if p not in ("/uczniowie", "/generator", "/zestawy")]
)
def test_placeholder_pages_after_login(tutor, path):
    response = tutor.get(path)
    assert response.status_code == 200
    assert "Wkrótce" in response.text


def test_wrong_password_fails(client):
    response = login(client, "wrong")
    assert response.status_code == 401
    assert "Nieprawidłowe hasło." in response.text
    assert SESSION_COOKIE not in client.cookies
    assert client.get("/").status_code == 303


def test_non_ascii_password(make_client):
    client = make_client(TUTOR_PASSWORD="zażółć")
    assert login(client, "zazolc").status_code == 401
    assert login(client, "zażółć").status_code == 303


def test_correct_password_shows_dashboard(client):
    response = login(client, PASSWORD)
    assert response.status_code == 303
    assert response.headers["location"] == "/"
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=lax" in cookie
    assert "secure" not in cookie

    dashboard = client.get("/")
    assert dashboard.status_code == 200
    assert "Cześć!" in dashboard.text
    for path in TUTOR_PAGES[1:] + ["/logout"]:
        assert path in dashboard.text
    assert client.get("/login").headers["location"] == "/"


def test_cookie_is_secure_by_default(make_client):
    client = make_client(COOKIE_SECURE="1")
    assert "secure" in login(client, PASSWORD).headers["set-cookie"].lower()


def test_tampered_cookie_is_rejected(client):
    client.cookies.set(SESSION_COOKIE, "eyJyb2xlIjoidHV0b3IifQ.forged.signature")
    assert client.get("/").status_code == 303


def test_logout(tutor):
    response = tutor.post("/logout")
    assert response.status_code == 303
    assert response.headers["location"] == "/login"
    assert tutor.get("/").status_code == 303


def test_throttling_after_five_failures(client):
    attacker = {"CF-Connecting-IP": "203.0.113.7"}
    for _ in range(5):
        assert login(client, "wrong", attacker).status_code == 401
    assert login(client, "wrong", attacker).status_code == 429
    assert login(client, PASSWORD, attacker).status_code == 429
    # Other clients are not affected.
    assert login(client, PASSWORD, {"X-Forwarded-For": "198.51.100.1, 10.0.0.1"}).status_code == 303


def test_forwarded_for_uses_first_address(client):
    for hop in range(5):
        login(client, "wrong", {"X-Forwarded-For": f"203.0.113.9, 10.0.0.{hop}"})
    assert login(client, PASSWORD, {"X-Forwarded-For": "203.0.113.9"}).status_code == 429


def test_successful_login_resets_the_counter(client):
    for _ in range(4):
        login(client, "wrong")
    assert login(client, PASSWORD).status_code == 303
    for _ in range(5):
        assert login(client, "wrong").status_code == 401


def test_throttle_window_expires():
    now = [0.0]
    throttle = LoginThrottle(clock=lambda: now[0])
    assert all(throttle.acquire("client") for _ in range(5))
    assert not throttle.acquire("client")
    now[0] = 15 * 60 - 1
    assert not throttle.acquire("client")
    now[0] = 15 * 60
    assert throttle.acquire("client")


def test_throttle_memory_is_bounded(monkeypatch):
    monkeypatch.setattr(LoginThrottle, "MAX_CLIENTS", 10)
    throttle = LoginThrottle()
    for number in range(100):
        throttle.acquire(f"client-{number}")
    assert len(throttle._attempts) <= 10


def test_login_disabled_without_password(make_client):
    client = make_client(TUTOR_PASSWORD="")
    page = client.get("/login")
    assert page.status_code == 200
    assert LOGIN_DISABLED in page.text
    for password in ("", "test"):
        response = login(client, password)
        assert response.status_code == 403
        assert LOGIN_DISABLED in response.text
        assert SESSION_COOKIE not in client.cookies


def test_secret_key_created_once_and_reused(make_client, data_dir):
    first = make_client()
    key_file = data_dir / "secret_key"
    key = key_file.read_text()
    assert len(key) >= 32
    if os.name == "posix":
        assert stat.S_IMODE(key_file.stat().st_mode) == 0o600
    login(first, PASSWORD)

    second = make_client()
    assert key_file.read_text() == key
    assert load_secret_key(data_dir) == key
    # A session survives a restart because the key is reused.
    second.cookies.update(first.cookies)
    assert second.get("/").status_code == 200
    assert sorted(p.name for p in data_dir.iterdir() if "secret" in p.name) == ["secret_key"]
