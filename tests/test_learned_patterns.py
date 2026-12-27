from mediarename.core.learned_patterns import apply_pattern, build_pattern
from mediarename.core.models import Identification, VideoFile
from mediarename.core.title_model import OptionalTitleModel
from mediarename.data.database import Database


def _confirm_example(tmp_path, filename, title, kind, season, episode, folder_name="entrada"):
    source_dir = tmp_path / folder_name
    source_dir.mkdir(exist_ok=True)
    source = source_dir / filename
    source.write_bytes(b"video")
    stat = source.stat()
    video = VideoFile(str(source), source.name, source.suffix,
                      stat.st_size, str(stat.st_mtime_ns))
    db = Database(tmp_path / "learning.db")
    job = db.start_scan(str(source_dir), str(tmp_path / "output"))
    db.store_scan(job, [video], [])
    db.save_identifications(job, [
        Identification(str(source), None, None, None, "unknown", None, 0,
                       "review", ("Needs manual confirmation",))
    ])
    review = db.list_pending_reviews()[0]
    db.resolve_review(review["review_id"], title=title, collection_type=kind,
                      season=season, episode=episode)
    return db


def test_learns_unknown_series_numeric_layout_and_reuses_it(tmp_path):
    db = _confirm_example(
        tmp_path, "Serie Alpha 008Q2.mkv", "Serie Alpha", "series", 2, 8
    )
    model = OptionalTitleModel(db)
    result = model.identify_from_learned_pattern(
        "Serie Alpha 009Q2.mkv"
    )
    assert result is not None
    assert result["collection_type"] == "series"
    assert result["season"] == 2
    assert result["episode"] == 9
    assert result["pattern"] == "learned_pattern"


def test_learns_novel_chapter_layout_without_season(tmp_path):
    db = _confirm_example(
        tmp_path, "Novela Ejemplo Capitulo 008 Vol 1.mkv",
        "Novela Ejemplo", "novel", None, 8
    )
    model = OptionalTitleModel(db)
    result = model.identify_from_learned_pattern(
        "Novela Ejemplo Capitulo 011 Vol 1.mkv"
    )
    assert result is not None
    assert result["collection_type"] == "novel"
    assert result["season"] is None
    assert result["episode"] == 11


def test_learned_pattern_requires_exact_layout_and_title(tmp_path):
    learned = build_pattern(
        "Serie Alpha 008Q2.mkv", "Serie Alpha", "series", 2, 8
    )
    assert learned is not None
    assert apply_pattern("Serie Alpha 009Q2.mkv", [learned])["episode"] == 9
    assert apply_pattern("Serie Alpha Q2 009.mkv", [learned]) is None
    assert apply_pattern("Serie Beta 009Q2.mkv", [learned]) is None


def test_conflicting_learned_mappings_are_not_applied():
    first = build_pattern("Serie Alpha 008Q2.mkv", "Serie Alpha", "series", 2, 8)
    second = build_pattern("Serie Alpha 008Q2.mkv", "Serie Alpha", "series", 8, 2)
    assert first and second
    assert apply_pattern("Serie Alpha 009Q2.mkv", [first, second]) is None


def test_learns_novel_number_only_chapters_from_collection_folder(tmp_path):
    db = _confirm_example(
        tmp_path, "001.mkv", "Novela Ejemplo", "novel", None, 1,
        folder_name="Novela Ejemplo"
    )
    model = OptionalTitleModel(db)
    result = model.identify_from_learned_pattern(
        "002.mkv", parent_name="Novela Ejemplo"
    )
    assert result is not None
    assert result["collection_type"] == "novel"
    assert result["season"] is None
    assert result["episode"] == 2



def test_pattern_management_lists_details_and_detects_conflicts(tmp_path):
    db = _confirm_example(
        tmp_path, "Serie Beta 008Q2.mkv", "Serie Beta", "series", 2, 8
    )
    records = db.list_learned_patterns()
    assert len(records) == 1
    item = records[0]
    assert item["enabled"] is True
    assert item["pattern"]["example"] == "Serie Beta 008Q2.mkv"
    assert item["pattern"]["episode_index"] == 0
    assert item["pattern"]["season_index"] == 1
    assert item["conflict"] is False


def test_disabling_pattern_preserves_it_but_excludes_it_from_model(tmp_path):
    db = _confirm_example(
        tmp_path, "Serie Gamma 008Q2.mkv", "Serie Gamma", "series", 2, 8
    )
    item = db.list_learned_patterns()[0]
    assert db.set_learned_pattern_enabled(item["id"], False) is True
    assert db.list_learned_patterns()[0]["enabled"] is False
    model = OptionalTitleModel(db)
    assert model.identify_from_learned_pattern("Serie Gamma 009Q2.mkv") is None
    assert db.set_learned_pattern_enabled(item["id"], True) is True
    model = OptionalTitleModel(db)
    assert model.identify_from_learned_pattern("Serie Gamma 009Q2.mkv")["episode"] == 9


def test_pattern_management_marks_conflicting_assignments(tmp_path):
    db = _confirm_example(
        tmp_path, "Serie Delta 008Q2.mkv", "Serie Delta", "series", 2, 8
    )
    with db.connect() as conn:
        collection_id = conn.execute(
            "SELECT id FROM collections WHERE normalized_title='serie delta' AND collection_type='series'"
        ).fetchone()["id"]
        from mediarename.core.learned_patterns import build_pattern, encode_pattern
        conflict = build_pattern("Serie Delta 008Q2.mkv", "Serie Delta", "series", 8, 2)
        conn.execute(
            "INSERT INTO learned_rules(scope,collection_id,rule_type,rule_value) VALUES('global',?,'filename_pattern',?)",
            (collection_id, encode_pattern(conflict)),
        )
    records = db.list_learned_patterns()
    assert len(records) == 2
    assert all(item["conflict"] for item in records)


def test_same_layout_for_different_collections_is_not_a_conflict(tmp_path):
    db = _confirm_example(
        tmp_path, "Serie Epsilon 008Q2.mkv", "Serie Epsilon", "series", 2, 8
    )
    other = build_pattern(
        "Serie Zeta 008Q2.mkv", "Serie Zeta", "series", 2, 8
    )
    assert other is not None
    with db.connect() as conn:
        collection_id = conn.execute(
            "SELECT id FROM collections WHERE normalized_title='serie epsilon' AND collection_type='series'"
        ).fetchone()["id"]
        other["title"] = "Serie Zeta"
        conn.execute(
            "INSERT INTO learned_rules(scope,collection_id,rule_type,rule_value) VALUES('global',?,'filename_pattern',?)",
            (collection_id, __import__("mediarename.core.learned_patterns", fromlist=["encode_pattern"]).encode_pattern(other)),
        )
    assert all(not item["conflict"] for item in db.list_learned_patterns())



def test_provider_pattern_survives_confirmation_and_database_reopen(tmp_path):
    db_path = tmp_path / "provider-learning.sqlite"
    source_dir = tmp_path / "Demon Slayer"
    source_dir.mkdir()
    filename = "#deeeemonssslayerrrssss-08 Sub Español Online gratis — JkAnime.mkv"
    source = source_dir / filename
    source.write_bytes(b"anime")
    stat = source.stat()
    video = VideoFile(str(source), source.name, source.suffix, stat.st_size, str(stat.st_mtime_ns))
    db = Database(db_path)
    job = db.start_scan(str(source_dir), str(tmp_path / "organized"))
    db.store_scan(job, [video], [])
    from mediarename.core.identification import identify
    db.save_identifications(job, [identify(str(source))])
    review = db.list_pending_reviews()[0]
    db.resolve_review(review["review_id"], title="Demon Slayer", collection_type="series",
                      season=1, episode=8, save_alias=filename)
    reopened = Database(db_path)
    model = OptionalTitleModel(reopened)
    result = model.identify_from_learned_pattern(
        "#deeeemonssslayerrrssss-09 Sub Español Online gratis — JkAnime.mkv",
        parent_name="Demon Slayer",
    )
    assert result is not None
    assert (result["title"], result["season"], result["episode"]) == ("Demon Slayer", 1, 9)

def test_anime_learning_persists_after_database_reopen_and_matches_next_episode(tmp_path):
    db_path = tmp_path / "anime-learning-reopen.db"
    source_dir = tmp_path / "anime-input"
    source_dir.mkdir()
    filename = "#deeeemonssslayerrrssss-08 Sub Español Online gratis — JkAnime.mkv"
    source = source_dir / filename
    source.write_bytes(b"video")
    stat = source.stat()
    video = VideoFile(str(source), source.name, source.suffix,
                      stat.st_size, str(stat.st_mtime_ns))
    db = Database(db_path)
    job = db.start_scan(str(source_dir), str(tmp_path / "output"))
    db.store_scan(job, [video], [])
    from mediarename.core.identification import identify
    db.save_identifications(job, [identify(str(source))])
    review = db.list_pending_reviews()[0]
    assert review["episode_number"] == 8
    db.resolve_review(review["review_id"], title="Demon Slayer", collection_type="series",
                      season=1, episode=8, save_alias=filename)

    # Reabrir SQLite con una instancia nueva simula cerrar y volver a ejecutar la app.
    reopened = Database(db_path)
    model = OptionalTitleModel(reopened)
    learned = model.identify_from_learned_pattern(
        "#deeeemonssslayerrrssss-09 Sub Español Online gratis — JkAnime.mkv"
    )
    assert learned is not None
    assert learned["title"] == "Demon Slayer"
    assert learned["collection_type"] == "series"
    assert learned["episode"] == 9
    # El alias también debe seguir disponible tras reiniciar.
    from mediarename.core.identification import normalize_collection_name
    aliases = model.alias_details()
    assert aliases[normalize_collection_name("deeeemonssslayerrrssss")] == ("Demon Slayer", "series")


def test_learned_pattern_handles_distorted_provider_alias_and_extension_noise():
    pattern = build_pattern(
        "#deeeemonssslayerrrssss-08 Sub Español Online gratis — JkAnime.mkv",
        "Demon Slayer", "series", 1, 8,
        context_title="Demon Slayer", source_title="deeeemonssslayerrrssss",
    )
    assert pattern is not None
    result = apply_pattern(
        "#deeeemonssslayerrrssss-09 Sub Español Online gratis — JkAnime.mkv",
        [pattern], parent_name="Demon Slayer",
    )
    assert result is not None
    assert result["title"] == "Demon Slayer"
    assert result["season"] == 1
    assert result["episode"] == 9


def test_distorted_provider_learning_requires_confirmed_collection_folder():
    pattern = build_pattern(
        "#deeeemonssslayerrrssss-08 Sub Español Online gratis — JkAnime.mkv",
        "Demon Slayer", "series", 1, 8,
        context_title="Demon Slayer", source_title="deeeemonssslayerrrssss",
    )
    assert pattern is not None
    assert apply_pattern(
        "#deeeemonssslayerrrssss-09 Sub Español Online gratis — JkAnime.mkv",
        [pattern], parent_name="Demon Slayer"
    )["episode"] == 9
    assert apply_pattern(
        "#deeeemonssslayerrrssss-09 Sub Español Online gratis — JkAnime.mkv",
        [pattern], parent_name="Another Anime"
    ) is None


def test_distorted_provider_pattern_is_not_learned_without_collection_context():
    assert build_pattern(
        "#deeeemonssslayerrrssss-08 Sub Español Online gratis — JkAnime.mkv",
        "Demon Slayer", "series", 1, 8,
        source_title="deeeemonssslayerrrssss",
    ) is None


def test_distorted_provider_pattern_is_not_learned_without_collection_context():
    assert build_pattern(
        "#deeeemonssslayerrrssss-08 Sub Español Online gratis — JkAnime.mkv",
        "Demon Slayer", "series", 1, 8,
        source_title="deeeemonssslayerrrssss",
    ) is None
