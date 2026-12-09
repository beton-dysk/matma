import sqlite3

import pytest

from app import db

TABLES = {"student", "skill_status", "skill_event", "worksheet", "attempt", "suggestion_dismissal"}


def table_names(connection):
    rows = connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
    return {row["name"] for row in rows}


def test_all_tables_exist(connection):
    assert TABLES <= table_names(connection)


def test_connection_pragmas(connection):
    assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    assert connection.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(
            "INSERT INTO skill_status (student_id, skill_id, status, updated_at) VALUES (99, 'x', 'ok', 'now')"
        )


def test_migrate_is_idempotent(tmp_path):
    path = tmp_path / "matma.db"
    latest = db.latest_version()
    assert db.migrate(path) == latest
    assert db.migrate(path) == latest


def test_migrations_apply_in_order_and_atomically(tmp_path):
    migrations = tmp_path / "migrations"
    migrations.mkdir()
    (migrations / "002_second.sql").write_text("ALTER TABLE a ADD COLUMN b TEXT;")
    (migrations / "001_first.sql").write_text("CREATE TABLE a (id INTEGER) -- no semicolon")
    path = tmp_path / "test.db"
    assert db.migrate(path, migrations) == 2

    (migrations / "003_broken.sql").write_text("CREATE TABLE c (id INTEGER); INSERT INTO missing VALUES (1);")
    with pytest.raises(sqlite3.OperationalError):
        db.migrate(path, migrations)
    conn = db.connect(path)
    try:
        assert db.schema_version(conn) == 2
        assert table_names(conn) == {"a"}
    finally:
        conn.close()
