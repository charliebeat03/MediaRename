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
