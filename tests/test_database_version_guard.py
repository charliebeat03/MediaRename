"""Apertura conservadora cuando la base procede de una versión más nueva."""

import sqlite3

import pytest

from mediarename.data.database import (
    SCHEMA_VERSION,
    Database,
    UnsupportedDatabaseVersionError,
)


def test_newer_schema_is_rejected_without_changing_database(tmp_path):
    path = tmp_path / "database-from-newer-version.sqlite"
    future_version = SCHEMA_VERSION + 1

    with sqlite3.connect(path) as conn:
        conn.execute(
            "CREATE TABLE preserved_records (id INTEGER PRIMARY KEY, value TEXT NOT NULL)"
        )
        conn.execute(
            "INSERT INTO preserved_records(id, value) VALUES(1, 'must remain untouched')"
        )
        conn.execute(f"PRAGMA user_version={future_version}")
        original_journal_mode = conn.execute("PRAGMA journal_mode").fetchone()[0]

    with pytest.raises(UnsupportedDatabaseVersionError) as error:
        Database(path)

    message = str(error.value).lower()
    assert str(future_version) in message
    assert str(SCHEMA_VERSION) in message
    assert "actualiza" in message
    assert "no se han modificado" in message

    with sqlite3.connect(path) as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == future_version
        assert conn.execute(
            "SELECT id, value FROM preserved_records"
        ).fetchall() == [(1, "must remain untouched")]
        assert conn.execute("PRAGMA journal_mode").fetchone()[0] == original_journal_mode
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


def test_current_and_older_schema_versions_still_initialize(tmp_path):
    for version in (0, SCHEMA_VERSION):
        path = tmp_path / f"schema-{version}.sqlite"
        if version:
            with sqlite3.connect(path) as conn:
                conn.execute(f"PRAGMA user_version={version}")

        database = Database(path)
        with database.connect() as conn:
            assert conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
            assert conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='media_files'"
            ).fetchone() is not None
