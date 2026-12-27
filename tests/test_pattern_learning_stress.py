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

 
def test_seeded_novel_is_identified_and_physically_organized_end_to_end(tmp_path):
    from mediarename.core.title_model import OptionalTitleModel
    from mediarename.ui.main_window import OrganizeWorker
    from mediarename.core.organizer import Organizer

    source = tmp_path / "entrada"
    destination = tmp_path / "biblioteca"
    source.mkdir()
    destination.mkdir()
    filename = "El Valle de Los Lobos Capítulo 0599.mp4"
    path = source / filename
    path.write_bytes(b"novel-chapter-fixture")
    db = Database(tmp_path / "novelas-e2e.sqlite")

    identified = identify(str(path), aliases=OptionalTitleModel(db).alias_details())
    assert (identified.title, identified.collection_type, identified.season,
            identified.episode, identified.status) == (
        "El Valle de Los Lobos", "novel", None, 599, "auto_candidate"
    )

    results = []
    errors = []
    worker = OrganizeWorker(db, str(source), str(destination))
    worker.completed.connect(results.append)
    worker.failed.connect(errors.append)
    worker.run()
    assert not errors
    assert len(results) == 1
    assert results[0]["moved"] == 1
    assert results[0]["pending"] == 0

    final = destination / "El Valle de Los Lobos" / "599-El Valle de Los Lobos.mp4"
    assert final.read_bytes() == b"novel-chapter-fixture"
    assert not path.exists()
    with db.connect() as conn:
        row = conn.execute("SELECT current_path,status FROM media_files WHERE id=1").fetchone()
    assert row["current_path"] == str(final) and row["status"] == "organized"
    organizer = Organizer(db)
    assert organizer.build_plan(results[0]["job"]) == []
    assert organizer.skipped_already_organized == 1


def test_learned_anime_season_pattern_is_persisted_and_organizes_next_chapter(tmp_path):
    from dataclasses import replace
    from mediarename.core.models import VideoFile
    from mediarename.core.organizer import Organizer
    from mediarename.core.title_model import OptionalTitleModel

    source = tmp_path / "entrada"
    collection_folder = source / "Demon Slayer"
    destination = tmp_path / "biblioteca"
    collection_folder.mkdir(parents=True)
    destination.mkdir()
    first_name = "deeeemonssslayerrrssss-08 Sub Español Online gratis — JkAnime.mkv"
    first_path = collection_folder / first_name
    first_path.write_bytes(b"anime-chapter-8")
    stat = first_path.stat()
    db = Database(tmp_path / "anime-e2e.sqlite")
    first_job = db.start_scan(str(source), str(destination))
    first_video = VideoFile(str(first_path), first_name, ".mkv", stat.st_size, str(stat.st_mtime_ns))
    db.store_scan(first_job, [first_video], [])
    initial = identify(str(first_path), parent_name="Demon Slayer", aliases=OptionalTitleModel(db).alias_details())
    assert initial.status == "review" and initial.episode == 8
    db.save_identifications(first_job, [initial])
    review = db.list_pending_reviews()[0]
    db.resolve_review(review["review_id"], title="Demon Slayer", collection_type="series",
                      season=1, episode=8, save_alias=first_name)

    # Reinicia el modelo y la conexión: el patrón debe venir de SQLite.
    restarted_model = OptionalTitleModel(Database(db.path))
    second_name = "deeeemonssslayerrrssss-09 Sub Español Online gratis — JkAnime.mkv"
    second_path = collection_folder / second_name
    second_path.write_bytes(b"anime-chapter-9")
    stat2 = second_path.stat()
    second_video = VideoFile(str(second_path), second_name, ".mkv", stat2.st_size, str(stat2.st_mtime_ns))
    second_job = db.start_scan(str(source), str(destination))
    db.store_scan(second_job, [second_video], [])
    learned = restarted_model.identify_from_learned_pattern(second_name, "Demon Slayer")
    assert learned is not None
    item = replace(initial, original_path=str(second_path), title=learned["title"],
                   collection_type=learned["collection_type"], season=learned["season"],
                   episode=learned["episode"], pattern=learned["pattern"],
                   confidence=learned["confidence"], status="auto_candidate")
    assert (item.title, item.season, item.episode, item.status) == ("Demon Slayer", 1, 9, "auto_candidate")
    db.save_identifications(second_job, [item])
    db.finish_scan(second_job, 1, "completed")
    organizer = Organizer(db)
    plan = organizer.build_plan(second_job)
    assert len(plan) == 1, db.get_organizer_candidates(second_job)
    moved, failures = organizer.execute(plan)
    assert moved == 1 and failures == []
    final = destination / "Demon Slayer" / "Demon Slayer T1" / "09-Demon Slayer T1.mkv"
    assert final.read_bytes() == b"anime-chapter-9"
    assert not second_path.exists()
    assert organizer.build_plan(second_job) == []
    assert organizer.skipped_already_organized == 1


def test_stress_full_pipeline_10k_mixed_novels_and_series(tmp_path):
    """Carga real de escaneo, identificación, SQLite, planificación y movimiento.

    MEDIARENAME_STRESS_COUNT=20000 permite repetir el mismo ensayo con 20k.
    En el runner Windows de CI se reduce a 200 para validar el sistema de archivos.
    """
    import os
    import time
    from mediarename.core.scanner import VideoScanner
    from mediarename.core.title_model import OptionalTitleModel

    count = int(os.environ.get(
        "MEDIARENAME_STRESS_COUNT",
        "200" if os.environ.get("MEDIARENAME_CI_WINDOWS") == "1" else "10000",
    ))
    source = tmp_path / "biblioteca_entrada"
    destination = tmp_path / "biblioteca_salida"
    source.mkdir()
    destination.mkdir()
    db = Database(tmp_path / "full-stress.sqlite")
    aliases = OptionalTitleModel(db).alias_details()

    started = time.perf_counter()
    series_titles = [
        "Banshee", "Breaking Bad", "Game of Thrones", "The Walking Dead",
        "Stranger Things", "Dark", "1899", "Ao no Hako", "Ao Ashi", "Black Clover",
    ]
    novel_titles = [
        "El Valle de Los Lobos", "El Beso del Escorpión", "El Sueño de Esref",
        "El Heredero El Llamado de Las Raices", "En El Limbo Unidos Por El Destino",
        "Entre Aguas", "Gelin", "Gonul Dagi", "Guller ve Gunahlar", "Karakuyu",
    ]
    for number in range(1, count + 1):
        item_index = (number - 1) // 2
        if number % 2:
            title = series_titles[item_index % len(series_titles)]
            episode = item_index // len(series_titles) + 1
            name = f"{title} S01E{episode:04d}.mkv"
        else:
            title = novel_titles[item_index % len(novel_titles)]
            chapter = item_index // len(novel_titles) + 1
            name = f"{title} Capítulo {chapter:04d}.mp4"
        (source / name).write_bytes(b"x")
    created_at = time.perf_counter()

    job = db.start_scan(str(source), str(destination))
    scan = VideoScanner().scan(str(source))
    assert len(scan.videos) == count and not scan.warnings
    scanned_at = time.perf_counter()
    db.store_scan(job, scan.videos, scan.warnings)
    identifications = [
        identify(video.full_path, aliases=aliases)
        for video in scan.videos
    ]
    assert all(item.status == "auto_candidate" for item in identifications)
    db.save_identifications(job, identifications)
    db.finish_scan(job, count, "completed")
    identified_at = time.perf_counter()

    organizer = Organizer(db)
    plan = organizer.build_plan(job)
    assert len(plan) == count
    moved, failures = organizer.execute(plan)
    assert moved == count and failures == []
    finished_at = time.perf_counter()

    assert len(list(destination.rglob("*.mkv"))) == (count + 1) // 2
    assert len(list(destination.rglob("*.mp4"))) == count // 2
    with db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM file_operations WHERE status='completed'").fetchone()[0] == count
        assert conn.execute("SELECT COUNT(*) FROM media_files WHERE status='organized'").fetchone()[0] == count
    print(
        "MEDI RENAME PERF "
        f"count={count} create={created_at-started:.2f}s "
        f"scan={scanned_at-created_at:.2f}s "
        f"identify_db={identified_at-scanned_at:.2f}s "
        f"organize={finished_at-identified_at:.2f}s "
        f"total={finished_at-started:.2f}s"
    )


def test_real_worker_reorganizes_confirmed_anime_after_learning_without_manual_db_shortcuts(tmp_path):
    from mediarename.ui.main_window import OrganizeWorker

    source = tmp_path / "entrada"
    collection_folder = source / "Demon Slayer"
    destination = tmp_path / "biblioteca"
    collection_folder.mkdir(parents=True)
    destination.mkdir()
    first_name = "deeeemonssslayerrrssss-08 Sub Español Online gratis — JkAnime.mkv"
    first_path = collection_folder / first_name
    first_path.write_bytes(b"anime-8")

    first_results = []
    first_errors = []
    first_worker = OrganizeWorker(Database(tmp_path / "worker-anime.sqlite"), str(source), str(destination))
    first_worker.completed.connect(first_results.append)
    first_worker.failed.connect(first_errors.append)
    first_worker.run()
    assert not first_errors
    assert len(first_results) == 1
    assert first_results[0]["moved"] == 0
    assert first_results[0]["pending"] == 1

    db = Database(tmp_path / "worker-anime.sqlite")
    review = db.list_pending_reviews()[0]
    db.resolve_review(
        review["review_id"],
        title="Demon Slayer",
        collection_type="series",
        season=1,
        episode=8,
        save_alias=first_name,
    )

    second_name = "deeeemonssslayerrrssss-09 Sub Español Online gratis — JkAnime.mkv"
    second_path = collection_folder / second_name
    second_path.write_bytes(b"anime-9")

    second_results = []
    second_errors = []
    second_worker = OrganizeWorker(db, str(source), str(destination))
    second_worker.completed.connect(second_results.append)
    second_worker.failed.connect(second_errors.append)
    second_worker.run()
    assert not second_errors
    assert len(second_results) == 1
    assert second_results[0]["moved"] == 2
    assert second_results[0]["pending"] == 0

    organized = destination / "Demon Slayer" / "Demon Slayer T1"
    assert (organized / "08-Demon Slayer T1.mkv").read_bytes() == b"anime-8"
    assert (organized / "09-Demon Slayer T1.mkv").read_bytes() == b"anime-9"
    assert not first_path.exists() and not second_path.exists()
