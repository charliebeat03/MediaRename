"""Recuperación idempotente de una migración SQLite v5→v7 parcialmente aplicada."""

import sqlite3

from mediarename.data.database import Database


def test_partial_v5_to_v7_migration_resumes_without_losing_data(tmp_path):
    path = tmp_path / "partially-migrated.sqlite"
    database = Database(path)
    database.save_setting("last_input_directory", "D:/Series/Entrada")
    collection_id = database.save_confirmed_alias("Serie de prueba", "series", "SP")
    job_id = database.start_scan("D:/Entrada", "D:/Biblioteca")

    with database.connect() as conn:
        media = conn.execute(
            """INSERT INTO media_files(
                scan_job_id, original_path, current_path, original_name,
                extension, file_size, modified_utc, collection_id, status
            ) VALUES(?,?,?,?,?,?,?,?,?)""",
            (
                job_id,
                "D:/Entrada/Serie S01E01.mkv",
                "D:/Biblioteca/Serie/01.mkv",
                "Serie S01E01.mkv",
                ".mkv",
                1234,
                "2026-12-05T00:00:00Z",
                collection_id,
                "organized",
            ),
        )
        media_id = media.lastrowid
        operation = conn.execute(
            """INSERT INTO file_operations(
                media_file_id, operation_type, source_path, destination_path, status
            ) VALUES(?,?,?,?,?)""",
            (
                media_id,
                "move",
                "D:/Entrada/Serie S01E01.mkv",
                "D:/Biblioteca/Serie/01.mkv",
                "completed",
            ),
        )
        operation_id = operation.lastrowid
        conn.execute(
            "INSERT INTO operation_history(operation_id,event_type,details) VALUES(?,?,?)",
            (operation_id, "completed", "Registro previo a recuperación"),
        )

        # Simula una migración interrumpida tras crear solo el primer índice v6.
        conn.execute("DROP INDEX ix_file_operations_media")
        conn.execute("DROP INDEX ix_operation_history_operation")
        conn.execute("PRAGMA user_version=5")

    # La reapertura debe completar solo los índices que faltan.
    recovered = Database(path)
    with recovered.connect() as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 7
        indexes = {
            row["name"]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='index'"
            )
        }
        assert {
            "ix_file_operations_status",
            "ix_file_operations_media",
            "ix_operation_history_operation",
            "ix_learned_rules_type_id",
            "ix_pending_review_media",
        } <= indexes

        assert conn.execute(
            "SELECT setting_value FROM app_settings WHERE setting_key='last_input_directory'"
        ).fetchone()[0] == "D:/Series/Entrada"
        assert conn.execute(
            "SELECT alias FROM aliases WHERE collection_id=?", (collection_id,)
        ).fetchone()[0] == "SP"
        assert tuple(
            conn.execute(
                "SELECT original_path,current_path,file_size,status FROM media_files WHERE id=?",
                (media_id,),
            ).fetchone()
        ) == (
            "D:/Entrada/Serie S01E01.mkv",
            "D:/Biblioteca/Serie/01.mkv",
            1234,
            "organized",
        )
        assert conn.execute(
            "SELECT status FROM file_operations WHERE id=?", (operation_id,)
        ).fetchone()[0] == "completed"
        assert conn.execute(
            "SELECT details FROM operation_history WHERE operation_id=?", (operation_id,)
        ).fetchone()[0] == "Registro previo a recuperación"
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []

    # La migración debe ser idempotente tras completarse.
    Database(path)
    with recovered.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM collections").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM aliases").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM media_files").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM file_operations").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM operation_history").fetchone()[0] == 1
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 7
