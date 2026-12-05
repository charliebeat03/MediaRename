"""Persistencia del directorio de usuario y arranque sobre una base existente."""

from pathlib import Path

from mediarename import app as app_module
from mediarename.data.database import Database


def test_localappdata_is_the_primary_persistent_location(monkeypatch, tmp_path):
    local = tmp_path / "Datos locales con espacios" / "Usuario ñ"
    roaming = tmp_path / "Roaming"
    monkeypatch.setenv("LOCALAPPDATA", str(local))
    monkeypatch.setenv("APPDATA", str(roaming))

    assert app_module.data_directory() == local / "MediaRename"


def test_empty_localappdata_falls_back_to_appdata(monkeypatch, tmp_path):
    roaming = tmp_path / "Roaming con espacios"
    monkeypatch.setenv("LOCALAPPDATA", "")
    monkeypatch.setenv("APPDATA", str(roaming))

    assert app_module.data_directory() == roaming / "MediaRename"


def test_missing_windows_environment_uses_home_fallback(monkeypatch, tmp_path):
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    monkeypatch.delenv("APPDATA", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)

    assert app_module.data_directory() == tmp_path / ".local" / "share" / "MediaRename"


def test_frozen_install_location_does_not_redirect_user_database(
    monkeypatch, tmp_path
):
    user_data = tmp_path / "AppData" / "Local"
    install_dir = tmp_path / "Program Files" / "MediaRename"
    extraction_dir = tmp_path / "_MEI12345"
    monkeypatch.setenv("LOCALAPPDATA", str(user_data))
    monkeypatch.setenv("APPDATA", "")
    monkeypatch.setattr(app_module.sys, "executable", str(install_dir / "Media Rename.exe"))
    monkeypatch.setattr(app_module.sys, "_MEIPASS", str(extraction_dir), raising=False)

    assert app_module.data_directory() == user_data / "MediaRename"
    assert app_module.data_directory() != install_dir / "MediaRename"
    assert app_module.data_directory() != extraction_dir / "MediaRename"


def test_application_startup_preserves_existing_user_database(
    monkeypatch, tmp_path
):
    user_data = tmp_path / "Perfil de usuario ñ" / "AppData Local" / "MediaRename"
    user_data.mkdir(parents=True)
    database_path = user_data / "mediarename.db"

    original = Database(database_path)
    original.save_setting("last_input_directory", "D:/Biblioteca/Series")
    collection_id = original.save_confirmed_alias(
        "Serie Persistente", "series", "SP"
    )

    class FakeApplication:
        def __init__(self, _argv):
            self.application_name = None

        def setApplicationName(self, name):
            self.application_name = name

        def exec_(self):
            return 23

    class FakeWindow:
        def __init__(self, database):
            self.database = database
            self.shown = False

        def show(self):
            self.shown = True

    created = {}

    def fake_window(database):
        window = FakeWindow(database)
        created["window"] = window
        return window

    monkeypatch.setenv("LOCALAPPDATA", str(user_data.parent))
    monkeypatch.setenv("APPDATA", "")
    monkeypatch.setattr(app_module, "configure_logging", lambda: user_data / "logs" / "mediarename.log")
    monkeypatch.setattr(app_module, "QApplication", FakeApplication)
    monkeypatch.setattr(app_module, "MainWindow", fake_window)

    assert app_module.main() == 23
    assert created["window"].shown is True
    assert created["window"].database.path == database_path
    assert database_path.is_file()

    reopened = Database(database_path)
    assert reopened.get_setting("last_input_directory") == "D:/Biblioteca/Series"
    assert reopened.get_confirmed_alias_details()["sp"] == (
        "Serie Persistente",
        "series",
    )
    with reopened.connect() as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 6
        assert conn.execute("SELECT COUNT(*) FROM collections").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM aliases").fetchone()[0] == 1
        assert conn.execute(
            "SELECT id FROM collections WHERE id=?", (collection_id,)
        ).fetchone() is not None
