import pytest

from app import db
from app.main import SECURITY_HEADERS


def test_healthz_ok_with_current_schema(client, connection):
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert connection.execute("PRAGMA user_version").fetchone()[0] == db.latest_version()


def test_healthz_fails_on_schema_mismatch(client, connection):
    connection.execute("PRAGMA user_version = 0")
    connection.commit()
    assert client.get("/healthz").status_code == 503


def test_robots_txt_disallows_everything(client):
    response = client.get("/robots.txt")
    assert response.status_code == 200
    assert response.text == "User-agent: *\nDisallow: /\n"


@pytest.mark.parametrize("path", ["/healthz", "/login", "/", "/static/app.js", "/u/unknown", "/nope"])
def test_security_headers(client, path):
    headers = client.get(path).headers
    for name, value in SECURITY_HEADERS.items():
        assert headers[name] == value


def test_api_docs_are_disabled(client):
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404


@pytest.mark.parametrize("path", [
    "/static/app.js",
    "/static/app.css",
    "/static/vendor/pico/pico.min.css",
    "/static/vendor/htmx/htmx.min.js",
    "/static/vendor/katex/katex.min.js",
    "/static/vendor/katex/katex.min.css",
    "/static/vendor/katex/contrib/auto-render.min.js",
    "/static/vendor/katex/fonts/KaTeX_Main-Regular.woff2",
])
def test_assets_are_served_locally(client, path):
    assert client.get(path).status_code == 200


def test_pages_load_no_external_assets(tutor):
    html = tutor.get("/").text
    assert '<html lang="pl">' in html
    assert "http://" not in html
    assert "https://" not in html
