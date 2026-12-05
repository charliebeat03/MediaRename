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
