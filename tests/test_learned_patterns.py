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
        "Serie Alpha 009Q2.mkv", title="Serie Alpha"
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
        "Novela Ejemplo Capitulo 011 Vol 1.mkv", title="Novela Ejemplo"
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
