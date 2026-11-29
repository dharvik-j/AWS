import json
import secrets
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.api.http import Request  # noqa: E402
from app.api.routes import router  # noqa: E402
from app.config import reset_settings  # noqa: E402
from app.services import auth  # noqa: E402
from app.services.store import MemoryStore, set_store  # noqa: E402

TEST_USER = "test-responder"
TEST_PASSWORD = secrets.token_urlsafe(12)  # generated per run, never stored

SION = {"lat": 19.04652, "lon": 72.86328}
KURLA = {"lat": 19.06528, "lon": 72.87938}
DADAR_EAST = {"lat": 19.01625, "lon": 72.85223}


@pytest.fixture(autouse=True)
def fresh_env():
    reset_settings(
        store="memory",
        token_secret=secrets.token_hex(32),
        responders_json=json.dumps({TEST_USER: auth.hash_password(TEST_PASSWORD, iterations=1000)}),
        weather_enabled=False,
        reports_per_window=6,
    )
    store = MemoryStore()
    set_store(store)
    yield store


class Client:
    def __init__(self, ip="203.0.113.7"):
        self.ip = ip
        self.token = None

    def call(self, method, path, body=None, query=None, auth_token=None):
        headers = {"origin": "http://localhost:5173"}
        token = auth_token or self.token
        if token:
            headers["authorization"] = f"Bearer {token}"
        req = Request(method=method, path=path, query=query or {}, headers=headers,
                      body=json.dumps(body).encode() if body is not None else b"", source_ip=self.ip)
        resp = router.dispatch(req)
        return resp.status, resp.body, resp.headers

    def login(self):
        status, body, _ = self.call("POST", "/api/v1/auth/login", {"username": TEST_USER, "password": TEST_PASSWORD})
        assert status == 200, body
        self.token = body["token"]
        return self


@pytest.fixture
def client():
    return Client()


@pytest.fixture
def responder():
    return Client(ip="198.51.100.20").login()
