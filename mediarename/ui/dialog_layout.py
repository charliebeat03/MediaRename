from __future__ import annotations

from PyQt5.QtWidgets import QApplication


def fit_dialog_to_screen(dialog, preferred_width, preferred_height,
                         minimum_width=480, minimum_height=360, margin=24):
    """Limita tamaño y posición del diálogo al área visible del monitor."""
    screen = None
    parent = dialog.parentWidget()
    if parent is not None and parent.windowHandle() is not None:
        screen = parent.windowHandle().screen()
    if screen is None:
        screen = QApplication.primaryScreen()
    if screen is None:
        dialog.resize(preferred_width, preferred_height)
        return

    available = screen.availableGeometry()
    width = min(preferred_width, max(320, available.width() - margin * 2))
    height = min(preferred_height, max(280, available.height() - margin * 2))
    dialog.setMinimumSize(min(minimum_width, width), min(minimum_height, height))
    dialog.resize(width, height)

    center = parent.frameGeometry().center() if parent is not None and parent.isVisible() else available.center()
    x = max(available.left(), min(center.x() - width // 2, available.right() - width + 1))
    y = max(available.top(), min(center.y() - height // 2, available.bottom() - height + 1))
    dialog.move(x, y)
