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
    # availableGeometry está expresada en píxeles lógicos de Qt. No imponer
    # mínimos fijos de 320x280: con escalado DPI alto o pantallas pequeñas
    # esos mínimos podían superar el área real y volver a cortar el diálogo.
    available_width = max(1, int(available.width()))
    available_height = max(1, int(available.height()))
    safe_margin = max(0, int(margin))
    horizontal_margin = min(safe_margin, max(0, (available_width - 1) // 2))
    vertical_margin = min(safe_margin, max(0, (available_height - 1) // 2))
    max_width = max(1, available_width - horizontal_margin * 2)
    max_height = max(1, available_height - vertical_margin * 2)
    width = min(max(1, int(preferred_width)), max_width)
    height = min(max(1, int(preferred_height)), max_height)

    min_width = min(max(1, int(minimum_width)), width)
    min_height = min(max(1, int(minimum_height)), height)
    dialog.setMinimumSize(min_width, min_height)
    dialog.resize(width, height)

    center = parent.frameGeometry().center() if parent is not None and parent.isVisible() else available.center()
    x = max(available.left(), min(center.x() - width // 2, available.right() - width + 1))
    y = max(available.top(), min(center.y() - height // 2, available.bottom() - height + 1))
    dialog.move(x, y)
