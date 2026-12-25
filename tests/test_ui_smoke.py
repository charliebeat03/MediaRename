"""Smoke tests for the RC4.4 animated progress UI."""
import os
import pytest
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PyQt5.QtWidgets import QApplication
from mediarename.ui.main_window import WaveProgressBar, ShimmerLabel

_APP = None

def _app():
    global _APP
    if os.environ.get("MEDIARENAME_CI_HEADLESS") == "1":
        pytest.skip("Los smoke tests de animación Qt requieren escritorio interactivo.")
    if _APP is None:
        _APP = QApplication.instance() or QApplication([])
    return _APP


def test_wave_progress_bar_preserves_busy_animation_and_progress_value():
    app = _app()
    bar = WaveProgressBar()
    assert bar.minimumHeight() == 18
    assert bar.maximumHeight() == 22
    bar.setBusy(True)
    assert bar._busy is True
    assert bar._timer.isActive()
    bar.setValue(42)
    assert bar._value == 42
    bar.setBusy(False)
    assert bar._busy is False
    assert not bar._timer.isActive()
    bar.deleteLater()
    app.processEvents()


def test_status_shimmer_animation_starts_and_stops():
    app = _app()
    label = ShimmerLabel('Organizando…')
    label.setActive(True)
    assert label._active is True
    assert label._timer.isActive()
    label.setActive(False)
    assert label._active is False
    assert not label._timer.isActive()
    label.deleteLater()
    app.processEvents()
