import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QScrollArea
import pytest

from mediarename.ui.review_dialog import ReviewDialog
from mediarename.ui.main_window import PreferencesDialog


class _DialogDatabase:
    def list_pending_reviews(self):
        return []

    def get_setting(self, key, default=""):
        return default

    def save_setting(self, key, value):
        return True


@pytest.fixture(scope="module")
def qapp():
    if os.environ.get("MEDIARENAME_CI_HEADLESS") == "1":
        pytest.skip("Los widgets completos requieren una sesión de escritorio; CI valida la geometría sin renderizar Qt.")
    return QApplication.instance() or QApplication([])


@pytest.mark.parametrize("dialog_type", [ReviewDialog, PreferencesDialog])
def test_long_dialogs_fit_available_screen_and_have_scroll_area(qapp, dialog_type):
    dialog = dialog_type(_DialogDatabase())
    screen = QApplication.primaryScreen()
    assert screen is not None
    available = screen.availableGeometry()

    assert dialog.width() <= available.width()
    assert dialog.height() <= available.height()
    assert dialog.minimumWidth() <= available.width()
    assert dialog.minimumHeight() <= available.height()
    assert dialog.findChild(QScrollArea) is not None
    dialog.close()


@pytest.mark.parametrize("screen_size", [(240, 180), (24, 16)])
def test_dialog_never_exceeds_tiny_available_geometry(monkeypatch, screen_size):
    from PyQt5.QtCore import QRect
    from mediarename.ui.dialog_layout import fit_dialog_to_screen

    class _Screen:
        def availableGeometry(self):
            return QRect(0, 0, screen_size[0], screen_size[1])

    class _Dialog:
        def __init__(self):
            self.minimum = (0, 0)
            self.size = (0, 0)
            self.position = (0, 0)

        def parentWidget(self):
            return None

        def setMinimumSize(self, width, height):
            self.minimum = (width, height)

        def resize(self, width, height):
            self.size = (width, height)

        def move(self, x, y):
            self.position = (x, y)

    screen = _Screen()
    monkeypatch.setattr(QApplication, "primaryScreen", staticmethod(lambda: screen))
    dialog = _Dialog()
    fit_dialog_to_screen(dialog, 900, 700)

    width, height = dialog.size
    x, y = dialog.position
    assert 1 <= width <= screen_size[0]
    assert 1 <= height <= screen_size[1]
    assert 1 <= dialog.minimum[0] <= width
    assert 1 <= dialog.minimum[1] <= height
    assert 0 <= x <= screen_size[0] - width
    assert 0 <= y <= screen_size[1] - height
