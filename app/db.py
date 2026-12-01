"""SQLite helpers and the migration runner.

The database lives at ``$DATA_DIR/matma.db``. Routes receive one connection per
request through :func:`get_db`. Nothing is committed automatically: wrap writes
in ``with db:``.
"""
from __future__ import annotations

import re
import sqlite3
from collections.abc import Iterator
from pathlib import Path

from fastapi import Request

DB_FILENAME = "matma.db"
MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "migrations"
_MIGRATION_RE = re.compile(r"^(\d{3})_\w+\.sql$")


def db_path(data_dir: Path) -> Path:
    return data_dir / DB_FILENAME


def connect(path: Path) -> sqlite3.Connection:
    # FastAPI may run a dependency and its endpoint on different worker threads.
    # A connection still belongs to a single request.
    conn = sqlite3.connect(path, timeout=5, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def get_db(request: Request) -> Iterator[sqlite3.Connection]:
    """FastAPI dependency: a connection that is closed after the request."""
    conn = connect(db_path(request.app.state.settings.data_dir))
    try:
        yield conn
    finally:
        conn.close()


def list_migrations(directory: Path = MIGRATIONS_DIR) -> list[tuple[int, Path]]:
    """Return ``(number, path)`` for every ``NNN_*.sql`` file, in order."""
    found: dict[int, Path] = {}
    for path in directory.glob("*.sql"):
        match = _MIGRATION_RE.match(path.name)
        if not match:
            raise RuntimeError(f"unexpected migration file name: {path.name}")
        number = int(match.group(1))
        if number in found:
            raise RuntimeError(f"duplicate migration number: {path.name}")
        found[number] = path
    return sorted(found.items())


def latest_version(directory: Path = MIGRATIONS_DIR) -> int:
    migrations = list_migrations(directory)
    return migrations[-1][0] if migrations else 0


def schema_version(conn: sqlite3.Connection) -> int:
    return conn.execute("PRAGMA user_version").fetchone()[0]


def migrate(path: Path, directory: Path = MIGRATIONS_DIR) -> int:
    """Apply pending migrations, each in its own transaction. Return the schema version."""
    conn = connect(path)
    try:
        current = schema_version(conn)
        for number, script in list_migrations(directory):
            if number <= current:
                continue
            sql = script.read_text(encoding="utf-8")
            try:
                conn.executescript(f"BEGIN;\n{sql}\n;\nPRAGMA user_version = {number};\nCOMMIT;")
            except sqlite3.Error:
                conn.rollback()
                raise
            current = number
        return current
    finally:
        conn.close()
