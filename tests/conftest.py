from collections.abc import Callable, Iterator

import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import create_app

PASSWORD = "test"


@pytest.fixture
def data_dir(tmp_path):
    return tmp_path / "data"


@pytest.fixture
def make_client(data_dir, monkeypatch) -> Iterator[Callable[..., TestClient]]:
    """Factory for started clients; keyword arguments override environment variables."""
    started: list[TestClient] = []

    def factory(**env: str) -> TestClient:
        values = {"DATA_DIR": str(data_dir), "TUTOR_PASSWORD": PASSWORD, "COOKIE_SECURE": "0", **env}
        for key, value in values.items():
            monkeypatch.setenv(key, value)
        client = TestClient(create_app(), follow_redirects=False)
        client.__enter__()  # runs the lifespan: migrations and secret key
        started.append(client)
        return client

    yield factory
    for client in started:
        client.__exit__(None, None, None)


@pytest.fixture
def client(make_client) -> TestClient:
    return make_client()


@pytest.fixture
def tutor(client) -> TestClient:
    """The default client, logged in as the tutor."""
    response = client.post("/login", data={"password": PASSWORD})
    assert response.status_code == 303
    return client


@pytest.fixture
def connection(client, data_dir):
    conn = db.connect(db.db_path(data_dir))
    yield conn
    conn.close()
