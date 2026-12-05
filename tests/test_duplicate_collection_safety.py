from pathlib import Path

from mediarename.core.models import Identification, VideoFile
from mediarename.data.database import Database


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


def test_homonymous_aliases_keep_collection_type_and_ambiguous_alias_is_omitted(tmp_path):
    db = Database(tmp_path / "homonymous-aliases.db")

    series_id = db.save_confirmed_alias("Aurora", "series", "Aurora Original")
    novel_id = db.save_confirmed_alias("Aurora", "novel", "Aurora Original")

    assert series_id != novel_id
    aliases = db.list_aliases()
    shared = [item for item in aliases if item["alias"] == "Aurora Original"]
    assert len(shared) == 2
    assert {item["collection_type"] for item in shared} == {"series", "novel"}
    assert {item["collection_title"] for item in shared} == {"Aurora"}

    # El alias compartido no puede resolver automáticamente a uno de los dos tipos.
    details = db.get_confirmed_alias_details()
    assert "aurora original" not in details
    assert "aurora" not in details

    db.save_confirmed_alias("Aurora", "series", "Aurora Serie")
    db.save_confirmed_alias("Aurora", "novel", "Aurora Novela")
    details = db.get_confirmed_alias_details()
    assert details["aurora serie"] == ("Aurora", "series")
    assert details["aurora novela"] == ("Aurora", "novel")
