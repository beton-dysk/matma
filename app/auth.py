"""Tutor sessions, login throttling and student link tokens."""
from __future__ import annotations

import hmac
import os
import secrets
import sqlite3
import tempfile
import threading
import time
from collections.abc import Callable
from pathlib import Path

from fastapi import HTTPException, Request, Response
from itsdangerous import BadData, URLSafeTimedSerializer

SESSION_COOKIE = "matma_session"
SESSION_MAX_AGE = 30 * 24 * 60 * 60  # seconds
SECRET_KEY_FILENAME = "secret_key"
LOGIN_URL = "/login"


# --------------------------------------------------------------------------- secret key

def load_secret_key(data_dir: Path) -> str:
    """Read the session signing key, creating it (mode 0600) on first start."""
    path = data_dir / SECRET_KEY_FILENAME
    try:
        key = path.read_text(encoding="ascii").strip()
    except FileNotFoundError:
        key = ""
    if key:
        return key
    key = secrets.token_urlsafe(32)
    # mkstemp creates the file with mode 0600; the rename makes the write atomic.
    fd, tmp = tempfile.mkstemp(dir=data_dir, prefix=".secret_key-")
    with os.fdopen(fd, "w", encoding="ascii") as handle:
        handle.write(key)
    os.replace(tmp, path)
    return key


# --------------------------------------------------------------------------- tutor session

def _serializer(request: Request) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(request.app.state.secret_key, salt="tutor-session")


def check_password(candidate: str, expected: str) -> bool:
    """Constant-time comparison. An empty expected password never matches."""
    if not expected:
        return False
    return hmac.compare_digest(candidate.encode("utf-8"), expected.encode("utf-8"))


def is_tutor(request: Request) -> bool:
    token = request.cookies.get(SESSION_COOKIE)
    if not token or not request.app.state.settings.tutor_password:
        return False
    try:
        data = _serializer(request).loads(token, max_age=SESSION_MAX_AGE)
    except BadData:
        return False
    return data == {"role": "tutor"}


def start_session(request: Request, response: Response) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        _serializer(request).dumps({"role": "tutor"}),
        max_age=SESSION_MAX_AGE,
        path="/",
        httponly=True,
        samesite="lax",
        secure=request.app.state.settings.cookie_secure,
    )


def end_session(request: Request, response: Response) -> None:
    response.delete_cookie(
        SESSION_COOKIE,
        path="/",
        httponly=True,
        samesite="lax",
        secure=request.app.state.settings.cookie_secure,
    )


def require_tutor(request: Request) -> None:
    """FastAPI dependency protecting tutor-only routes."""
    if is_tutor(request):
        return
    if request.headers.get("HX-Request") == "true":
        # htmx follows HX-Redirect with a full page load instead of swapping the login page in.
        raise HTTPException(status_code=401, headers={"HX-Redirect": LOGIN_URL})
    raise HTTPException(status_code=303, headers={"Location": LOGIN_URL})


# --------------------------------------------------------------------------- throttling

def client_id(request: Request) -> str:
    """Identify a client behind Cloudflare / Traefik for login throttling."""
    for header in ("CF-Connecting-IP", "X-Forwarded-For"):
        value = request.headers.get(header, "").split(",")[0].strip()
        if value:
            return value[:64]
    return request.client.host if request.client else "unknown"


class LoginThrottle:
    """In-memory limit of failed logins per client within a sliding window."""

    MAX_CLIENTS = 10_000

    def __init__(self, limit: int = 5, window: float = 15 * 60,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self.limit = limit
        self.window = window
        self.clock = clock
        self._attempts: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def acquire(self, client: str) -> bool:
        """Reserve one attempt; False when the client is blocked.

        Every attempt counts as a failure until :meth:`reset` is called, so parallel
        requests cannot get past the limit.
        """
        with self._lock:
            now = self.clock()
            if len(self._attempts) >= self.MAX_CLIENTS:
                self._prune(now)
            recent = [at for at in self._attempts.get(client, []) if now - at < self.window]
            allowed = len(recent) < self.limit
            if allowed:
                recent.append(now)
            self._attempts[client] = recent
            return allowed

    def reset(self, client: str) -> None:
        with self._lock:
            self._attempts.pop(client, None)

    def _prune(self, now: float) -> None:
        for client, attempts in list(self._attempts.items()):
            if not attempts or now - attempts[-1] >= self.window:
                del self._attempts[client]
        # Still full (many active clients): forget the oldest entries.
        while len(self._attempts) >= self.MAX_CLIENTS:
            del self._attempts[next(iter(self._attempts))]


# --------------------------------------------------------------------------- student links

def new_link_token() -> str:
    return secrets.token_urlsafe(16)


def student_by_token(db: sqlite3.Connection, token: str) -> sqlite3.Row | None:
    """The student owning a link token; None for unknown, disabled or archived students."""
    if not token:
        return None
    return db.execute(
        "SELECT * FROM student WHERE link_token = ? AND archived_at IS NULL", (token,)
    ).fetchone()
