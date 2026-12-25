import sqlite3

from mediarename.data.database import Database


def _insert_collection(conn, title, normalized):
    return conn.execute(
        """INSERT INTO collections(title,normalized_title,collection_type)
           VALUES(?,?,'series')""",
        (title, normalized),
    ).lastrowid


def test_ao_ashi_wrong_collection_merges_into_existing_collection(tmp_path):
    path = tmp_path / "ao-ashi-merge.db"
    db = Database(path)
    with db.connect() as conn:
        wrong_id = _insert_collection(conn, "Ao Ashi Season", "ao ashi season")
        correct_id = _insert_collection(conn, "Ao Ashi", "ao ashi")
        wrong_season = conn.execute(
            "INSERT INTO seasons(collection_id,season_number,display_name) VALUES(?,?,?)",
            (wrong_id, 2, "Temporada 2"),
        ).lastrowid
        correct_season = conn.execute(
            "INSERT INTO seasons(collection_id,season_number,display_name) VALUES(?,?,?)",
            (correct_id, 2, "Temporada 2"),
        ).lastrowid
        media_id = conn.execute(
            """INSERT INTO media_files(
                original_path,current_path,original_name,extension,file_size,
                modified_utc,collection_id,season_id,episode_number,status
            ) VALUES(?,?,?,?,?,?,?,?,?,?)""",
            ("D:/Anime/04-Ao Ashi Season T2.avi",
             "D:/Anime/04-Ao Ashi Season T2.avi",
             "04-Ao Ashi Season T2.avi", ".avi", 1024,
             "2026-12-25T00:00:00Z", wrong_id, wrong_season, 4, "organized"),
        ).lastrowid
        conn.execute(
            "INSERT INTO aliases(collection_id,alias,normalized_alias) VALUES(?,?,?)",
            (wrong_id, "Ao Ashi Season", "ao ashi season"),
        )
        conn.execute(
            """INSERT INTO learned_rules(scope,collection_id,rule_type,rule_value)
               VALUES('collection',?,'manual_confirmation','old => Ao Ashi Season [series]')""",
            (wrong_id,),
        )
        conn.execute(
            "INSERT INTO expected_episodes(collection_id,season_number,expected_total) VALUES(?,?,?)",
            (wrong_id, 2, 24),
        )
        conn.execute(
            "INSERT INTO missing_episodes(collection_id,season_number,episode_number) VALUES(?,?,?)",
            (wrong_id, 2, 5),
        )
        conn.execute("PRAGMA user_version=6")

    upgraded = Database(path)
    with upgraded.connect() as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 7
        assert conn.execute(
            "SELECT COUNT(*) FROM collections WHERE normalized_title='ao ashi season'"
        ).fetchone()[0] == 0
        media = conn.execute(
            "SELECT collection_id,season_id,episode_number FROM media_files WHERE id=?",
            (media_id,),
        ).fetchone()
        assert tuple(media) == (correct_id, correct_season, 4)
        assert conn.execute(
            "SELECT collection_id FROM learned_rules WHERE rule_value LIKE 'old %'"
        ).fetchone()[0] == correct_id
        assert conn.execute(
            "SELECT expected_total FROM expected_episodes WHERE collection_id=? AND season_number=2",
            (correct_id,),
        ).fetchone()[0] == 24
        assert conn.execute(
            "SELECT episode_number FROM missing_episodes WHERE collection_id=? AND season_number=2",
            (correct_id,),
        ).fetchone()[0] == 5
    assert upgraded.get_confirmed_alias_details()["ao ashi season"] == (
        "Ao Ashi", "series"
    )
    backup_path = path.with_name(path.name + ".pre-v7.bak")
    assert backup_path.is_file()
    with sqlite3.connect(backup_path) as backup:
        assert backup.execute("PRAGMA user_version").fetchone()[0] == 6
        assert backup.execute(
            "SELECT title FROM collections WHERE id=?", (wrong_id,)
        ).fetchone()[0] == "Ao Ashi Season"


def test_ao_ashi_wrong_collection_is_renamed_when_no_canonical_row_exists(tmp_path):
    path = tmp_path / "ao-ashi-rename.db"
    db = Database(path)
    with db.connect() as conn:
        collection_id = _insert_collection(conn, "Ao Ashi Season", "ao ashi season")
        conn.execute(
            "INSERT INTO aliases(collection_id,alias,normalized_alias) VALUES(?,?,?)",
            (collection_id, "Ao Ashi Season", "ao ashi season"),
        )
        conn.execute("PRAGMA user_version=6")

    upgraded = Database(path)
    with upgraded.connect() as conn:
        row = conn.execute(
            "SELECT title,normalized_title FROM collections WHERE id=?",
            (collection_id,),
        ).fetchone()
        assert tuple(row) == ("Ao Ashi", "ao ashi")
    assert upgraded.get_confirmed_alias_details()["ao ashi season"] == (
        "Ao Ashi", "series"
    )
