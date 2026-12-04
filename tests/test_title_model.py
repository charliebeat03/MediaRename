from mediarename.core.title_model import OptionalTitleModel
from mediarename.data.database import Database


def test_seed_model_suggests_known_series_without_external_dependencies():
    model = OptionalTitleModel()
    result = model.suggest("banshee 3x09 1080p.mkv")
    assert result is not None
    assert result["title"] == "Banshee"
    assert result["collection_type"] == "series"


def test_model_learns_confirmed_alias_from_local_database(tmp_path):
    db = Database(tmp_path / "learning.db")
    db.save_confirmed_alias("Mi producción", "novel", "MPX")
    model = OptionalTitleModel(db)
    result = model.suggest("MPX 004.mp4")
    assert result is not None
    assert result["title"] == "Mi producción"
    assert result["collection_type"] == "novel"


def test_model_does_not_suggest_for_empty_or_tiny_filename():
    model = OptionalTitleModel()
    assert model.suggest("01.mkv") is None
    assert model.suggest("") is None


def test_manual_review_automatically_teaches_filename_alias_without_alias_field(tmp_path):
    db = Database(tmp_path / "review-learning.db")
    job_id = db.start_scan(str(tmp_path), str(tmp_path))
    original_name = "banshee 3x009.mkv"
    current_path = str(tmp_path / original_name)
    with db.connect() as conn:
        media_id = conn.execute(
            """INSERT INTO media_files(scan_job_id,original_path,current_path,original_name,
               extension,file_size,modified_utc,status)
               VALUES(?,?,?,?,?,?,?,'scanned')""",
            (job_id, current_path, current_path, original_name, ".mkv", 100, "2026-01-01T00:00:00"),
        ).lastrowid
        conn.execute(
            """INSERT INTO identification_results(media_file_id,title_candidate,season_number,
               episode_number,collection_type,matched_pattern,confidence,status,reasons)
               VALUES(?,?,NULL,NULL,'unknown','unknown',30,'review','No identificado')""",
            (media_id, None),
        )
        review_id = conn.execute(
            "INSERT INTO review_items(media_file_id,reason) VALUES(?,?)",
            (media_id, "No se pudo identificar"),
        ).lastrowid
        conn.execute(
            "INSERT INTO review_items(media_file_id,reason) VALUES(?,?)",
            (media_id, "Incidencia duplicada de un escaneo anterior"),
        )

    db.resolve_review(
        review_id, title="Banshee", collection_type="series",
        season=3, episode=9, save_alias="",
    )
    aliases = db.get_confirmed_alias_details()
    assert aliases["banshee"] == ("Banshee", "series")
    assert db.list_pending_reviews() == []

    model = OptionalTitleModel(db)
    suggestion = model.suggest("banshee 3x6.mkv")
    assert suggestion is not None
    assert suggestion["title"] == "Banshee"
    assert suggestion["collection_type"] == "series"


def test_successful_reidentification_resolves_old_pending_review(tmp_path):
    from mediarename.core.models import Identification

    db = Database(tmp_path / "review-cleanup.db")
    job_id = db.start_scan(str(tmp_path), str(tmp_path))
    original_name = "Banshee 3x6.mkv"
    current_path = str(tmp_path / original_name)
    with db.connect() as conn:
        media_id = conn.execute(
            """INSERT INTO media_files(scan_job_id,original_path,current_path,original_name,
               extension,file_size,modified_utc,status)
               VALUES(?,?,?,?,?,?,?,'scanned')""",
            (job_id, current_path, current_path, original_name, ".mkv", 100, "2026-01-01T00:00:00"),
        ).lastrowid
        conn.execute(
            "INSERT INTO review_items(media_file_id,reason) VALUES(?,?)",
            (media_id, "Revisión antigua"),
        )

    item = Identification(
        current_path, "Banshee", 3, 6, "series", "NxN", 96,
        "auto_candidate", (),
    )
    db.save_identifications(job_id, [item])
    assert db.list_pending_reviews() == []
