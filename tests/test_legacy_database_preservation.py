"""Regresión de migración: una base previa a RC4.6 debe conservar sus datos."""
from mediarename.data.database import Database


def test_rc45_database_upgrade_to_v7_preserves_user_data(tmp_path):
    db_path = tmp_path / "legacy-rc45.sqlite"
    db = Database(db_path)

    # Simula una instalación RC4.5 con datos reales acumulados.
    db.save_setting("last_input_directory", "D:/Series/Entrada")
    db.save_setting("disabled_learned_pattern_ids", "[17]")

    collection_id = db.save_confirmed_alias("Serie Histórica", "series", "SH")
    job_id = db.start_scan("D:/Entrada", "D:/Biblioteca")
    with db.connect() as conn:
        media = conn.execute(
            """INSERT INTO media_files(
                scan_job_id, original_path, current_path, original_name,
                extension, file_size, modified_utc, collection_id,
                episode_number, status
            ) VALUES(?,?,?,?,?,?,?,?,?,?)""",
            (
                job_id, "D:/Entrada/Serie S01E01.mkv",
                "D:/Entrada/Serie S01E01.mkv", "Serie S01E01.mkv",
                ".mkv", 1024, "2026-01-02T03:04:05Z",
                collection_id, 1, "reviewed",
            ),
        )
        media_id = media.lastrowid
        conn.execute(
            """INSERT INTO learned_rules(
                scope, collection_id, rule_type, rule_value
            ) VALUES('collection', ?, 'filename_pattern', ?)""",
            (collection_id, '{"title":"Serie Histórica","signature":"#Q#"}'),
        )
        conn.execute(
            """INSERT INTO identification_results(
                media_file_id, title_candidate, season_number, episode_number,
                collection_type, matched_pattern, confidence, status, reasons
            ) VALUES(?,?,?,?,?,?,?,?,?)""",
            (
                media_id, "Serie Histórica", 1, 1, "series",
                "learned_pattern", 96, "confirmed", "Regla aprendida",
            ),
        )
        conn.execute(
            """INSERT INTO review_items(media_file_id, reason, description, status, resolution)
            VALUES(?,?,?,?,?)""",
            (media_id, "Confirmación manual", "Revisado por el usuario",
             "resolved", "Colección confirmada"),
        )
        operation = conn.execute(
            """INSERT INTO file_operations(
                media_file_id, operation_type, source_path, destination_path,
                status, completed_at
            ) VALUES(?,?,?,?,?,?)""",
            (
                media_id, "move", "D:/Entrada/Serie S01E01.mkv",
                "D:/Biblioteca/Serie/Temporada 1/01.mkv",
                "completed", "2026-01-02T03:05:00Z",
            ),
        )
        conn.execute(
            """INSERT INTO operation_history(operation_id, event_type, details)
            VALUES(?,?,?)""",
            (operation.lastrowid, "completed", "Movimiento confirmado"),
        )

        # Los tres índices se introdujeron en la migración de versión 6.
        conn.execute("DROP INDEX IF EXISTS ix_file_operations_status")
        conn.execute("DROP INDEX IF EXISTS ix_file_operations_media")
        conn.execute("DROP INDEX IF EXISTS ix_operation_history_operation")
        conn.execute("PRAGMA user_version=5")

    # Abrir con el código actual debe ejecutar la migración 5 -> 6 sin limpiar datos.
    upgraded = Database(db_path)
    assert upgraded.get_setting("last_input_directory") == "D:/Series/Entrada"
    assert upgraded.get_setting("disabled_learned_pattern_ids") == "[17]"
    assert upgraded.get_confirmed_alias_details()["sh"] == (
        "Serie Histórica", "series"
    )

    with upgraded.connect() as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 7
        assert conn.execute(
            "SELECT COUNT(*) FROM media_files WHERE id=?", (media_id,)
        ).fetchone()[0] == 1
        assert conn.execute(
            "SELECT COUNT(*) FROM identification_results WHERE media_file_id=?",
            (media_id,),
        ).fetchone()[0] == 1
        assert tuple(conn.execute(
            "SELECT status, resolution FROM review_items WHERE media_file_id=?",
            (media_id,),
        ).fetchone()) == ("resolved", "Colección confirmada")
        assert conn.execute(
            "SELECT COUNT(*) FROM learned_rules WHERE collection_id=?",
            (collection_id,),
        ).fetchone()[0] == 1
        assert conn.execute(
            "SELECT COUNT(*) FROM file_operations WHERE media_file_id=?",
            (media_id,),
        ).fetchone()[0] == 1
        assert conn.execute(
            "SELECT details FROM operation_history"
        ).fetchone()[0] == "Movimiento confirmado"

        indexes = {
            row["name"] for row in conn.execute(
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

    # Reabrir una segunda vez no debe duplicar ni alterar registros.
    Database(db_path)
    with upgraded.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM collections").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM aliases").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM learned_rules").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM operation_history").fetchone()[0] == 1
