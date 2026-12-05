from pathlib import Path

from mediarename.core.models import Identification, VideoFile
from mediarename.data.database import Database
from mediarename.core.organizer import Organizer


def _save_scan(db, tmp_path, records):
    """records: (filename, title, season, episode, collection_type)."""
    source = tmp_path / "input"
    source.mkdir(exist_ok=True)
    destination = tmp_path / "library"
    job = db.start_scan(str(source), str(destination))
    videos = []
    identifications = []
    for index, (filename, title, season, episode, collection_type) in enumerate(records):
        path = source / filename
        path.write_bytes(f"synthetic-{index}".encode())
        videos.append(VideoFile(
            str(path), filename, path.suffix, path.stat().st_size,
            f"2026-01-01T00:00:{index:02d}+00:00",
        ))
        identifications.append(Identification(
            str(path), title, season, episode, collection_type,
            "synthetic-explicit-marker", 98, "auto_candidate",
        ))
    db.store_scan(job, videos, [])
    db.save_identifications(job, identifications)
    db.finish_scan(job, len(videos), "completed")
    return job, identifications


def test_same_series_episode_in_two_files_is_sent_to_review(tmp_path):
    db = Database(tmp_path / "duplicates.db")
    job, identifications = _save_scan(db, tmp_path, [
        ("Show S01E03.mkv", "Show", 1, 3, "series"),
        ("Show 1x03 copy.mkv", "Show", 1, 3, "series"),
    ])

    updated = db.flag_duplicate_episodes(job, identifications)

    assert all(item.status == "review" for item in updated)
    assert all(any("Posible duplicado" in reason for reason in item.reasons) for item in updated)
    assert len(db.list_pending_reviews()) == 2
    with db.connect() as conn:
        statuses = [row[0] for row in conn.execute(
            "SELECT status FROM identification_results ORDER BY media_file_id"
        )]
    assert statuses == ["review", "review"]


def test_same_episode_number_in_different_seasons_is_not_a_duplicate(tmp_path):
    db = Database(tmp_path / "seasons.db")
    job, identifications = _save_scan(db, tmp_path, [
        ("Show S01E03.mkv", "Show", 1, 3, "series"),
        ("Show S02E03.mkv", "Show", 2, 3, "series"),
    ])

    updated = db.flag_duplicate_episodes(job, identifications)

    assert [item.status for item in updated] == ["auto_candidate", "auto_candidate"]
    assert db.list_pending_reviews() == []


def test_same_title_and_number_but_series_and_novel_are_distinct(tmp_path):
    db = Database(tmp_path / "types.db")
    job, identifications = _save_scan(db, tmp_path, [
        ("Aurora S01E03.mkv", "Aurora", 1, 3, "series"),
        ("Aurora Capitulo 003.mp4", "Aurora", None, 3, "novel"),
    ])

    updated = db.flag_duplicate_episodes(job, identifications)

    assert [item.status for item in updated] == ["auto_candidate", "auto_candidate"]
    assert db.list_pending_reviews() == []
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT c.id, c.normalized_title, c.collection_type, m.episode_number "
            "FROM media_files m JOIN collections c ON c.id=m.collection_id "
            "ORDER BY c.collection_type"
        ).fetchall()
    assert len(rows) == 2
    assert {row["collection_type"] for row in rows} == {"series", "novel"}
    assert len({row["id"] for row in rows}) == 2
    assert {row["normalized_title"] for row in rows} == {"aurora"}

    plan = Organizer(db).build_plan(job)
    assert len(plan) == 2
    destinations = {item.destination for item in plan}
    series_destination = next(path for path in destinations if "T1" in Path(path).parent.name)
    novel_destination = next(path for path in destinations if path.endswith("003-Aurora.mp4"))
    assert Path(series_destination).parent.name == "Aurora T1"
    assert Path(series_destination).parent.parent.name == "Aurora"
    assert Path(novel_destination).parent.name == "Aurora"
    assert Path(novel_destination) != Path(series_destination)


def test_duplicate_novel_chapters_are_reviewed_without_inventing_seasons(tmp_path):
    db = Database(tmp_path / "novel-duplicates.db")
    job, identifications = _save_scan(db, tmp_path, [
        ("Novel Cap 012.mp4", "Novel", None, 12, "novel"),
        ("Novel Chapter 12 copy.mp4", "Novel", None, 12, "novel"),
    ])

    updated = db.flag_duplicate_episodes(job, identifications)

    assert all(item.status == "review" for item in updated)
    assert len(db.list_pending_reviews()) == 2
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT season_number, episode_number FROM identification_results ORDER BY media_file_id"
        ).fetchall()
    assert [row["season_number"] for row in rows] == [None, None]
    assert [row["episode_number"] for row in rows] == [12, 12]



def test_same_title_series_and_novel_keep_separate_aliases_and_no_ambiguous_alias(tmp_path):
    from mediarename.core.identification import identify

    db = Database(tmp_path / "alias-collision.db")
    series_id = db.save_confirmed_alias("Aurora", "series", "Auro")
    novel_id = db.save_confirmed_alias("Aurora", "novel", "Auro")

    assert series_id != novel_id
    aliases = db.get_confirmed_alias_details()
    assert "auro" not in aliases

    series = identify("Auro S01E02.mkv", aliases=aliases)
    novel = identify("Auro Capitulo 002.mp4", aliases=aliases)
    assert (series.title, series.collection_type, series.season, series.episode) == (
        "Auro", "series", 1, 2
    )
    # Como el alias está compartido por una serie y una novela, el marcador
    # Capítulo por sí solo no debe decidir el tipo: se conserva para revisión.
    assert (novel.title, novel.collection_type, novel.season, novel.episode, novel.status) == (
        "Auro", "unknown", None, 2, "review"
    )


def test_manual_review_of_homonymous_types_keeps_collection_ids_and_aliases_separate(tmp_path):
    db = Database(tmp_path / "review-homonyms.db")
    def add_pending(name):
        job = db.start_scan("/input", "/output")
        with db.connect() as conn:
            cur = conn.execute(
                """INSERT INTO media_files(scan_job_id,original_path,current_path,original_name,
                   extension,file_size,modified_utc,status)
                   VALUES(?,?,?,?,?,?,?,?)""",
                (job, f"/input/{name}", f"/input/{name}", name, ".mp4", 100,
                 "2026-01-01T00:00:00", "scanned"),
            )
            media_id = cur.lastrowid
            conn.execute(
                """INSERT INTO identification_results(media_file_id,title_candidate,season_number,
                   episode_number,collection_type,matched_pattern,confidence,status,reasons)
                   VALUES(?,?,?,?,?,?,?,?,?)""",
                (media_id, "Aurora", None, 2, "unknown", "chapter", 90, "review", "Tipo sin confirmar"),
            )
            conn.execute(
                "INSERT INTO review_items(media_file_id,reason) VALUES(?,?)",
                (media_id, "Tipo sin confirmar"),
            )
            review_id = conn.execute(
                "SELECT id FROM review_items WHERE media_file_id=?", (media_id,)
            ).fetchone()["id"]
        return review_id, media_id

    novel_review, novel_media = add_pending("AuroraCapitulo002.mp4")
    series_review, series_media = add_pending("AuroraS01E02.mp4")
    db.resolve_review(novel_review, title="Aurora", collection_type="novel",
                      season=None, episode=2, save_alias="AuroraAlt")
    db.resolve_review(series_review, title="Aurora", collection_type="series",
                      season=1, episode=2, save_alias="AuroraAlt")

    with db.connect() as conn:
        rows = conn.execute(
            "SELECT m.id media_id,m.collection_id,c.collection_type,c.title "
            "FROM media_files m JOIN collections c ON c.id=m.collection_id "
            "WHERE m.id IN (?,?) ORDER BY c.collection_type",
            (novel_media, series_media),
        ).fetchall()
    assert len(rows) == 2
    assert {row["collection_type"] for row in rows} == {"series", "novel"}
    assert len({row["collection_id"] for row in rows}) == 2
    assert "auroraalt" not in db.get_confirmed_alias_details()


def test_homonymous_series_and_novel_have_separate_missing_episode_reports(tmp_path):
    db = Database(tmp_path / "missing-homonyms.db")
    source = tmp_path / "input"
    source.mkdir()
    destination = tmp_path / "library"
    job = db.start_scan(str(source), str(destination))
    videos, identifications = [], []
    records = [
        ("Aurora S01E01.mkv", "Aurora", 1, 1, "series"),
        ("Aurora S01E03.mkv", "Aurora", 1, 3, "series"),
        ("Aurora Capitulo 001.mp4", "Aurora", None, 1, "novel"),
        ("Aurora Capitulo 003.mp4", "Aurora", None, 3, "novel"),
    ]
    for index, (filename, title, season, episode, kind) in enumerate(records):
        path = source / filename
        path.write_bytes(f"fixture-{index}".encode())
        videos.append(VideoFile(str(path), filename, path.suffix, path.stat().st_size,
                                f"2026-01-01T00:00:{index:02d}+00:00"))
        identifications.append(Identification(str(path), title, season, episode, kind,
                                              "synthetic", 98, "auto_candidate"))
    db.store_scan(job, videos, [])
    db.save_identifications(job, identifications)
    db.finish_scan(job, len(videos), "completed")
    db.save_expected_total("Aurora", "series", 1, 4)
    db.save_expected_total("Aurora", "novel", None, 5)

    report = db.get_missing_episode_report(job)
    assert len(report) == 2
    by_type = {item["collection_type"]: item for item in report}
    assert by_type["series"]["missing"] == [2, 4]
    assert by_type["novel"]["missing"] == [2, 4, 5]
