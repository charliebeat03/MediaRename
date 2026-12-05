"""Pruebas de regresión y estrés para patrones reales de descarga."""
import os
from dataclasses import replace

from mediarename.core.identification import identify
from mediarename.core.models import VideoFile
from mediarename.core.organizer import Organizer
from mediarename.data.database import Database


def test_real_world_filename_variants():
    cases = [
        ("SUITS 04T7.mkv", "Suits", 7, 4),
        ("suits 04t07.mkv", "Suits", 7, 4),
        ("SUITS 04Temp7.mkv", "Suits", 7, 4),
        ("SUITS 04Season7.mkv", "Suits", 7, 4),
        ("SUITS 04S7.mkv", "Suits", 7, 4),
        ("SUITS 04T7 1080p WEB-DL.mkv", "Suits", 7, 4),
        ("Banshee T3 006.mkv", "Banshee", 3, 6),
        ("Banshee HD T3 006 1080p.mkv", "Banshee", 3, 6),
        ("Banshee S03 006.mkv", "Banshee", 3, 6),
        ("Banshee Temp 3 006.mkv", "Banshee", 3, 6),
        ("Banshee temporada 3 006.mkv", "Banshee", 3, 6),
        ("Banshee 3-005.mkv", "Banshee", 3, 5),
        ("Banshee 3-5.mkv", "Banshee", 3, 5),
        ("Banshee 03-005.mkv", "Banshee", 3, 5),
        ("Banshee 3.005.mkv", "Banshee", 3, 5),
        ("SUITS Su7 E04.mkv", "Suits", 7, 4),
        ("SUITS E04 Su7.mkv", "Suits", 7, 4),
        ("SUITS Session 7 Episode 04.mkv", "Suits", 7, 4),
        ("SUITS Episode 04 Session 7.mkv", "Suits", 7, 4),
    ]
    for filename, title, season, episode in cases:
        item = identify("/tmp/" + filename)
        assert item.title == title, (filename, item)
        assert item.season == season, (filename, item)
        assert item.episode == episode, (filename, item)
        assert item.collection_type == "series", (filename, item)
        assert item.status == "auto_candidate", (filename, item)


def test_stress_1200_mixed_patterns_identify_and_move(tmp_path):
    source = tmp_path / "entrada"
    destination = tmp_path / "salida"
    source.mkdir()
    destination.mkdir()
    db = Database(tmp_path / "mediarename-stress.db")
    job = db.start_scan(str(source), str(destination))
    videos = []
    identifications = []
    count = 100 if os.environ.get("MEDIARENAME_CI_WINDOWS") == "1" else 400
    formats = (
        ("Suits", lambda season, episode: f"SUITS {episode:02d}T{season}"),
        ("Banshee", lambda season, episode: f"Banshee T{season} {episode:03d}"),
        ("La casa de papel", lambda season, episode: f"la casa de papel {season}-{episode:03d}"),
    )
    for title, formatter in formats:
        for index in range(count):
            season = index // 40 + 1
            episode = index % 40 + 1
            filename = formatter(season, episode) + ".mkv"
            path = source / filename
            path.write_bytes(b"synthetic-video")
            stat = path.stat()
            video = VideoFile(str(path), filename, ".mkv", stat.st_size, str(stat.st_mtime_ns))
            item = identify(str(path))
            assert item.title == title, (filename, item)
            assert item.season == season, (filename, item)
            assert item.episode == episode, (filename, item)
            assert item.status == "auto_candidate", (filename, item)
            videos.append(video)
            identifications.append(item)

    assert len(videos) == count * 3
    db.store_scan(job, videos, [])
    db.save_identifications(job, identifications)
    assert db.list_pending_reviews() == []
    organizer = Organizer(db)
    plan = organizer.build_plan(job)
    assert len(plan) == count * 3
    assert organizer.validate_plan(plan) == []
    moved, failures = organizer.execute(plan)
    assert moved == count * 3
    assert failures == []
    assert len(list(destination.rglob("*.mkv"))) == count * 3
    assert len(list(source.glob("*.mkv"))) == 0


def test_manual_review_learning_survives_next_scan_and_organizes(tmp_path):
    from mediarename.core.title_model import OptionalTitleModel

    source = tmp_path / "entrada"
    destination = tmp_path / "salida"
    source.mkdir()
    destination.mkdir()
    path = source / "Serie Nueva 04T7.mkv"
    path.write_bytes(b"synthetic-video")
    stat = path.stat()
    video = VideoFile(str(path), path.name, ".mkv", stat.st_size, str(stat.st_mtime_ns))
    db = Database(tmp_path / "learning.db")
    first_job = db.start_scan(str(source), str(destination))
    db.store_scan(first_job, [video], [])
    parsed = identify(str(path))
    # Simula un caso que el usuario tuvo que confirmar manualmente.
    db.save_identifications(first_job, [replace(parsed, status="review", confidence=60,
        reasons=("Confirmación manual simulada",))])
    pending = db.list_pending_reviews()
    assert len(pending) == 1
    db.resolve_review(pending[0]["review_id"], title="Serie Nueva", collection_type="series",
        season=7, episode=4, save_alias="")

    aliases = db.get_confirmed_alias_details()
    assert aliases["serie nueva"] == ("Serie Nueva", "series")
    model = OptionalTitleModel(db)
    suggestion = model.suggest("serie nueva T7 005.mkv")
    assert suggestion is not None
    assert suggestion["title"] == "Serie Nueva"

    # Reescaneo sin cambiar archivo: conserva la identificación confirmada.
    second_job = db.start_scan(str(source), str(destination))
    assert db.store_scan(second_job, [video], []) == []
    cached = db.load_identifications(second_job)
    confirmed = cached[str(path)]
    assert confirmed.status == "confirmed"
    assert confirmed.title == "Serie Nueva"
    assert confirmed.season == 7 and confirmed.episode == 4
    assert db.list_pending_reviews() == []

    organizer = Organizer(db)
    plan = organizer.build_plan(second_job)
    assert len(plan) == 1
    moved, failures = organizer.execute(plan)
    assert moved == 1
    assert failures == []
    assert (destination / "Serie Nueva" / "Serie Nueva T7" / "04-Serie Nueva T7.mkv").is_file()
