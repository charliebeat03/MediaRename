"""Pruebas de migración SQLite desde snapshots históricos v1-v4.

Los fixtures son esquemas SQLite sintéticos construidos desde las DDL de las
migraciones del proyecto y del esquema C# 0.1 conservado en
test_scanner_database.py. Nunca abren la base de datos personal.
"""
import sqlite3

import pytest

from mediarename.data.database import Database


_BASE_SCHEMA = """
CREATE TABLE app_settings(
    setting_key TEXT PRIMARY KEY,
    setting_value TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE scan_jobs(
    id INTEGER PRIMARY KEY,
    source_path TEXT NOT NULL,
    destination_path TEXT NOT NULL,
    started_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    finished_at TEXT,
    status TEXT NOT NULL DEFAULT 'running',
    files_scanned INTEGER NOT NULL DEFAULT 0,
    files_for_review INTEGER NOT NULL DEFAULT 0,
    error_message TEXT
);
CREATE TABLE collections(
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    normalized_title TEXT NOT NULL,
    collection_type TEXT NOT NULL CHECK(collection_type IN ('series','novel','unknown')),
    destination_path TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(normalized_title, collection_type)
);
CREATE TABLE seasons(
    id INTEGER PRIMARY KEY,
    collection_id INTEGER NOT NULL REFERENCES collections(id),
    season_number INTEGER NOT NULL CHECK(season_number >= 0),
    display_name TEXT,
    destination_path TEXT,
    UNIQUE(collection_id, season_number)
);
CREATE TABLE media_files(
    id INTEGER PRIMARY KEY,
    scan_job_id INTEGER REFERENCES scan_jobs(id),
    original_path TEXT NOT NULL,
    current_path TEXT NOT NULL,
    original_name TEXT NOT NULL,
    extension TEXT NOT NULL,
    file_size INTEGER NOT NULL,
    modified_utc TEXT NOT NULL,
    collection_id INTEGER REFERENCES collections(id),
    season_id INTEGER REFERENCES seasons(id),
    episode_number INTEGER,
    confidence REAL,
    status TEXT NOT NULL DEFAULT 'scanned',
    context_signature TEXT NOT NULL DEFAULT '',
    UNIQUE(current_path)
);
CREATE TABLE review_items(
    id INTEGER PRIMARY KEY,
    media_file_id INTEGER NOT NULL REFERENCES media_files(id) ON DELETE CASCADE,
    reason TEXT NOT NULL,
    description TEXT,
    status TEXT NOT NULL DEFAULT 'pending',
    resolution TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE file_operations(
    id INTEGER PRIMARY KEY,
    media_file_id INTEGER NOT NULL REFERENCES media_files(id),
    operation_type TEXT NOT NULL,
    source_path TEXT NOT NULL,
    destination_path TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    error_message TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at TEXT
);
CREATE TABLE operation_history(
    id INTEGER PRIMARY KEY,
    operation_id INTEGER NOT NULL REFERENCES file_operations(id),
    event_type TEXT NOT NULL,
    details TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


_V3_SCHEMA = """
CREATE TABLE aliases(
    id INTEGER PRIMARY KEY,
    collection_id INTEGER NOT NULL REFERENCES collections(id) ON DELETE CASCADE,
    alias TEXT NOT NULL,
    normalized_alias TEXT NOT NULL,
    UNIQUE(collection_id, normalized_alias)
);
CREATE TABLE learned_rules(
    id INTEGER PRIMARY KEY,
    scope TEXT NOT NULL CHECK(scope IN ('global','collection','provider')),
    collection_id INTEGER REFERENCES collections(id) ON DELETE CASCADE,
    provider_key TEXT,
    rule_type TEXT NOT NULL,
    rule_value TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE identification_results(
    id INTEGER PRIMARY KEY,
    media_file_id INTEGER NOT NULL REFERENCES media_files(id) ON DELETE CASCADE,
    title_candidate TEXT,
    season_number INTEGER,
    episode_number INTEGER,
    collection_type TEXT NOT NULL,
    matched_pattern TEXT,
    confidence INTEGER NOT NULL CHECK(confidence BETWEEN 0 AND 100),
    status TEXT NOT NULL,
    reasons TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(media_file_id)
);
CREATE TABLE expected_episodes(
    id INTEGER PRIMARY KEY,
    collection_id INTEGER NOT NULL REFERENCES collections(id) ON DELETE CASCADE,
    season_number INTEGER,
    expected_total INTEGER NOT NULL CHECK(expected_total > 0),
    UNIQUE(collection_id, season_number)
);
CREATE TABLE missing_episodes(
    id INTEGER PRIMARY KEY,
    collection_id INTEGER NOT NULL REFERENCES collections(id) ON DELETE CASCADE,
    season_number INTEGER,
    episode_number INTEGER NOT NULL,
    detected_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(collection_id, season_number, episode_number)
);
CREATE INDEX ix_media_scan_job ON media_files(scan_job_id);
CREATE INDEX ix_identification_status ON identification_results(status);
CREATE INDEX ix_alias_normalized ON aliases(normalized_alias);
"""


def _create_snapshot(path, version):
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys=ON")
    # context_signature se introdujo en v4. Los snapshots v1-v3 no deben
    # heredarla desde el esquema actual, pues eso omitiría el ALTER TABLE real.
    historical_base_schema = _BASE_SCHEMA
    if version < 4:
        historical_base_schema = historical_base_schema.replace(
            "    context_signature TEXT NOT NULL DEFAULT '',\n", ""
        )
    conn.executescript(historical_base_schema)
    conn.executescript("""
        CREATE INDEX ix_media_collection ON media_files(collection_id);
        CREATE INDEX ix_media_season_episode ON media_files(season_id, episode_number);
        CREATE INDEX ix_review_status ON review_items(status);
    """)
    if version >= 2:
        conn.executescript("""
            CREATE TABLE scan_job_warnings(
                id INTEGER PRIMARY KEY,
                scan_job_id INTEGER NOT NULL REFERENCES scan_jobs(id) ON DELETE CASCADE,
                message TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX ix_scan_jobs_started ON scan_jobs(started_at DESC);
        """)
    # La DDL histórica v1 ya incluía estas tablas; la migración v3
    # las crea con IF NOT EXISTS para bases C# antiguas que carecían de ellas.
    conn.executescript(_V3_SCHEMA)
    conn.execute(
        "INSERT INTO app_settings(setting_key, setting_value) VALUES(?, ?)",
        ("last_input_directory", "D:/Series/Entrada"),
    )
    conn.execute(
        "INSERT INTO app_settings(setting_key, setting_value) VALUES(?, ?)",
        ("disabled_learned_pattern_ids", "[17,23]"),
    )
    conn.execute(
        "INSERT INTO scan_jobs(id, source_path, destination_path, status, files_scanned) "
        "VALUES(1, ?, ?, 'completed', 1)",
        ("D:/Series/Entrada", "D:/Biblioteca"),
    )
    conn.execute(
        "INSERT INTO collections(id, title, normalized_title, collection_type) "
        "VALUES(1, 'Serie Histórica', 'serie historica', 'series')"
    )
    conn.execute(
        "INSERT INTO seasons(id, collection_id, season_number, display_name) "
        "VALUES(1, 1, 1, 'Temporada 1')"
    )
    conn.execute(
        """INSERT INTO media_files(
            id, scan_job_id, original_path, current_path, original_name,
            extension, file_size, modified_utc, collection_id, season_id,
            episode_number, confidence, status
        ) VALUES(1, 1, ?, ?, ?, '.mkv', 2048, ?, 1, 1, 7, 98, 'organized')""",
        (
            "D:/Series/Entrada/Serie S01E07.mkv",
            "D:/Biblioteca/Serie/Temporada 1/07.mkv",
            "Serie S01E07.mkv",
            "2026-01-02T03:04:05Z",
        ),
    )
    if version >= 4:
        conn.execute(
            "UPDATE media_files SET context_signature=? WHERE id=1",
            ("parent=Serie Histórica",),
        )
    conn.execute(
        """INSERT INTO review_items(
            id, media_file_id, reason, description, status, resolution
        ) VALUES(1, 1, 'Revisión histórica', 'Confirmada', 'resolved', 'Usuario confirmó')"""
    )
    conn.execute(
        """INSERT INTO file_operations(
            id, media_file_id, operation_type, source_path, destination_path,
            status, completed_at
        ) VALUES(1, 1, 'move', ?, ?, 'completed', '2026-01-02T03:05:00Z')""",
        (
            "D:/Series/Entrada/Serie S01E07.mkv",
            "D:/Biblioteca/Serie/Temporada 1/07.mkv",
        ),
    )
    conn.execute(
        "INSERT INTO operation_history(id, operation_id, event_type, details) "
        "VALUES(1, 1, 'completed', 'Movimiento confirmado')"
    )
    if version >= 2:
        conn.execute(
            "INSERT INTO scan_job_warnings(scan_job_id, message) VALUES(1, 'Aviso histórico')"
        )
    conn.execute(
        "INSERT INTO aliases(collection_id, alias, normalized_alias) "
        "VALUES(1, 'SH', 'sh')"
    )
    conn.execute(
        """INSERT INTO learned_rules(
            scope, collection_id, rule_type, rule_value
        ) VALUES('collection', 1, 'filename_pattern', '{"title":"Serie Histórica"}')"""
    )
    conn.execute(
        """INSERT INTO identification_results(
            media_file_id, title_candidate, season_number, episode_number,
            collection_type, matched_pattern, confidence, status, reasons
        ) VALUES(1, 'Serie Histórica', 1, 7, 'series', 'SxxExx', 98,
                 'confirmed', 'Marcadores explícitos')"""
    )
    conn.execute(
        "INSERT INTO expected_episodes(collection_id, season_number, expected_total) "
        "VALUES(1, 1, 10)"
    )
    conn.execute(
        "INSERT INTO missing_episodes(collection_id, season_number, episode_number) "
        "VALUES(1, 1, 8)"
    )
    # Comprueba que el snapshot representa la estructura de su versión,
    # no solo que lleva el número histórico en user_version.
    media_columns = {
        row[1] for row in conn.execute("PRAGMA table_info(media_files)")
    }
    assert ("context_signature" in media_columns) is (version >= 4)
    conn.execute(f"PRAGMA user_version={version}")
    conn.commit()
    conn.close()


@pytest.mark.parametrize("legacy_version", [1, 2, 3, 4])
def test_v1_to_v4_snapshots_upgrade_to_v7_without_losing_user_data(
    tmp_path, legacy_version
):
    path = tmp_path / f"legacy-v{legacy_version}.sqlite"
    _create_snapshot(path, legacy_version)

    db = Database(path)
    with db.connect() as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 7
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []

        assert conn.execute(
            "SELECT setting_value FROM app_settings WHERE setting_key='last_input_directory'"
        ).fetchone()[0] == "D:/Series/Entrada"
        assert conn.execute(
            "SELECT setting_value FROM app_settings WHERE setting_key='disabled_learned_pattern_ids'"
        ).fetchone()[0] == "[17,23]"
        assert tuple(conn.execute(
            "SELECT title, normalized_title, collection_type FROM collections WHERE id=1"
        ).fetchone()) == ("Serie Histórica", "serie historica", "series")
        assert tuple(conn.execute(
            "SELECT original_path, current_path, file_size, status FROM media_files WHERE id=1"
        ).fetchone()) == (
            "D:/Series/Entrada/Serie S01E07.mkv",
            "D:/Biblioteca/Serie/Temporada 1/07.mkv",
            2048,
            "organized",
        )
        assert tuple(conn.execute(
            "SELECT reason, status, resolution FROM review_items WHERE id=1"
        ).fetchone()) == ("Revisión histórica", "resolved", "Usuario confirmó")
        assert tuple(conn.execute(
            "SELECT operation_type, status, completed_at FROM file_operations WHERE id=1"
        ).fetchone()) == ("move", "completed", "2026-01-02T03:05:00Z")
        assert conn.execute(
            "SELECT details FROM operation_history WHERE id=1"
        ).fetchone()[0] == "Movimiento confirmado"

        if legacy_version >= 2:
            assert conn.execute(
                "SELECT message FROM scan_job_warnings WHERE scan_job_id=1"
            ).fetchone()[0] == "Aviso histórico"
        else:
            assert conn.execute("SELECT COUNT(*) FROM scan_job_warnings").fetchone()[0] == 0

        # Estas tablas ya forman parte de la DDL Python v1. La migración
        # v3 las crea únicamente para completar bases C# antiguas.
        assert conn.execute("SELECT alias FROM aliases WHERE collection_id=1").fetchone()[0] == "SH"
        assert conn.execute(
            "SELECT rule_value FROM learned_rules WHERE collection_id=1"
        ).fetchone()[0] == '{"title":"Serie Histórica"}'
        assert conn.execute(
            "SELECT title_candidate FROM identification_results WHERE media_file_id=1"
        ).fetchone()[0] == "Serie Histórica"
        assert conn.execute(
            "SELECT expected_total FROM expected_episodes WHERE collection_id=1"
        ).fetchone()[0] == 10
        assert conn.execute(
            "SELECT episode_number FROM missing_episodes WHERE collection_id=1"
        ).fetchone()[0] == 8

        context_signature = conn.execute(
            "SELECT context_signature FROM media_files WHERE id=1"
        ).fetchone()[0]
        if legacy_version == 4:
            assert context_signature == "parent=Serie Histórica"
        else:
            assert context_signature == ""

        indexes = {
            row[0] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='index'"
            )
        }
        assert {
            "ix_media_scan_job",
            "ix_identification_status",
            "ix_alias_normalized",
            "ix_expected_collection_season",
            "ix_missing_collection_season",
            "ix_file_operations_status",
            "ix_file_operations_media",
            "ix_operation_history_operation",
            "ix_learned_rules_type_id",
            "ix_pending_review_media",
        } <= indexes

    # La segunda apertura no debe duplicar filas ni volver a cambiar datos.
    Database(path)
    with db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM collections").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM media_files").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM operation_history").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM aliases").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM learned_rules").fetchone()[0] == 1


def test_legacy_csharp_v2_rows_survive_v3_and_v4_migrations(tmp_path):
    """La forma C# v0.1/v0.2 carece de tablas v3 y context_signature."""
    path = tmp_path / "legacy-csharp-v2.sqlite"
    conn = sqlite3.connect(path)
    legacy_schema = (
        _BASE_SCHEMA
        .replace("    context_signature TEXT NOT NULL DEFAULT '',\n", "")
        .replace(
            "collection_type TEXT NOT NULL CHECK(collection_type IN ('series','novel','unknown'))",
            "collection_type TEXT NOT NULL",
        )
        .replace("    UNIQUE(normalized_title, collection_type)\n", "")
        .replace("season_number INTEGER NOT NULL CHECK(season_number >= 0)", "season_number INTEGER NOT NULL")
        .replace("    UNIQUE(collection_id, season_number)\n", "")
        .replace("status TEXT NOT NULL DEFAULT 'scanned'", "status TEXT NOT NULL DEFAULT 'pending'")
        .replace(
            "media_file_id INTEGER NOT NULL REFERENCES media_files(id) ON DELETE CASCADE",
            "media_file_id INTEGER NOT NULL REFERENCES media_files(id)",
        )
    ).replace(",\n);", "\n);")
    conn.executescript(legacy_schema)
    conn.executescript("""
        CREATE TABLE scan_job_warnings(
            id INTEGER PRIMARY KEY,
            scan_job_id INTEGER NOT NULL REFERENCES scan_jobs(id),
            message TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
    """)
    conn.execute(
        "INSERT INTO scan_job_warnings(scan_job_id, message) VALUES(1, 'Aviso previo a migración')"
    )
    conn.execute(
        "INSERT INTO app_settings(setting_key, setting_value) VALUES('last_input_directory', 'E:/Archivo')"
    )
    conn.execute(
        "INSERT INTO scan_jobs(id, source_path, destination_path, status) "
        "VALUES(1, 'E:/Entrada', 'E:/Biblioteca', 'completed')"
    )
    conn.execute(
        "INSERT INTO collections(id, title, normalized_title, collection_type) "
        "VALUES(1, 'Colección Antigua', 'coleccion antigua', 'series')"
    )
    conn.execute(
        "INSERT INTO seasons(id, collection_id, season_number) VALUES(1, 1, 1)"
    )
    conn.execute(
        """INSERT INTO media_files(
            id, scan_job_id, original_path, current_path, original_name,
            extension, file_size, modified_utc, collection_id, season_id,
            episode_number, status
        ) VALUES(1, 1, 'E:/Entrada/Antigua S01E02.mkv',
                 'E:/Biblioteca/Antigua/02.mkv', 'Antigua S01E02.mkv',
                 '.mkv', 4096, '2025-05-06T07:08:09Z', 1, 1, 2, 'organized')"""
    )
    conn.execute(
        "INSERT INTO review_items(id, media_file_id, reason, status, resolution) "
        "VALUES(1, 1, 'Revisión antigua', 'resolved', 'Confirmada')"
    )
    conn.execute(
        "INSERT INTO file_operations(id, media_file_id, operation_type, source_path, destination_path, status) "
        "VALUES(1, 1, 'move', 'E:/Entrada/Antigua S01E02.mkv', "
        "'E:/Biblioteca/Antigua/02.mkv', 'completed')"
    )
    conn.execute(
        "INSERT INTO operation_history(id, operation_id, event_type, details) "
        "VALUES(1, 1, 'completed', 'Registro previo a migración')"
    )
    conn.execute("PRAGMA user_version=2")
    conn.commit()
    conn.close()

    db = Database(path)
    with db.connect() as upgraded:
        assert upgraded.execute("PRAGMA user_version").fetchone()[0] == 7
        assert upgraded.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert upgraded.execute("PRAGMA foreign_key_check").fetchall() == []
        assert upgraded.execute(
            "SELECT setting_value FROM app_settings WHERE setting_key='last_input_directory'"
        ).fetchone()[0] == "E:/Archivo"
        assert upgraded.execute(
            "SELECT message FROM scan_job_warnings WHERE scan_job_id=1"
        ).fetchone()[0] == "Aviso previo a migración"
        assert tuple(upgraded.execute(
            "SELECT original_path, current_path, file_size, status FROM media_files WHERE id=1"
        ).fetchone()) == (
            "E:/Entrada/Antigua S01E02.mkv",
            "E:/Biblioteca/Antigua/02.mkv",
            4096,
            "organized",
        )
        assert tuple(upgraded.execute(
            "SELECT reason, status, resolution FROM review_items WHERE id=1"
        ).fetchone()) == ("Revisión antigua", "resolved", "Confirmada")
        assert upgraded.execute(
            "SELECT details FROM operation_history WHERE id=1"
        ).fetchone()[0] == "Registro previo a migración"
        assert upgraded.execute(
            "SELECT context_signature FROM media_files WHERE id=1"
        ).fetchone()[0] == ""
        assert upgraded.execute("SELECT COUNT(*) FROM aliases").fetchone()[0] == 0
        assert upgraded.execute("SELECT COUNT(*) FROM learned_rules").fetchone()[0] == 0
        assert upgraded.execute("SELECT COUNT(*) FROM identification_results").fetchone()[0] == 0

    Database(path)
    with db.connect() as reopened:
        assert reopened.execute("SELECT COUNT(*) FROM media_files").fetchone()[0] == 1
        assert reopened.execute("SELECT COUNT(*) FROM operation_history").fetchone()[0] == 1
        assert reopened.execute("SELECT COUNT(*) FROM scan_job_warnings").fetchone()[0] == 1

