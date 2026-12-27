from __future__ import annotations

import logging

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDialog, QFormLayout,
    QGroupBox, QHeaderView, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
    QPushButton, QScrollArea, QSpinBox, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget, QFrame,
)
from mediarename.ui.dialog_layout import fit_dialog_to_screen
from mediarename.core.review_learning import refresh_pending_reviews


class ReviewDialog(QDialog):
    """Bandeja de correcciones. Confirma metadatos, no mueve archivos físicos."""

    def __init__(self, database, parent=None):
        super().__init__(parent)
        self.database = database
        self.rows = []
        self.setWindowTitle("MediaRename Revisar | Correcciones pendientes")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(2, 2, 8, 2)
        content_layout.setSpacing(10)

        heading = QLabel("MediaRename Revisar")
        heading.setObjectName("title")
        content_layout.addWidget(heading)
        intro = QLabel(
            "Aquí aparecen únicamente los vídeos cuya identificación necesita ayuda. "
            "Selecciona una fila, comprueba los datos y guarda la corrección. "
            "El archivo original no se mueve ni se renombra desde esta pantalla."
        )
        intro.setWordWrap(True)
        intro.setObjectName("hint")
        content_layout.addWidget(intro)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            ["Archivo detectado", "Título sugerido", "Temporada · capítulo", "¿Por qué revisar?"]
        )
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.itemSelectionChanged.connect(self._load_selected)
        self.table.setMinimumHeight(130)
        self.table.setMaximumHeight(250)
        content_layout.addWidget(self.table)

        group = QGroupBox("Corrige la identificación seleccionada")
        form = QFormLayout(group)
        self.path_label = QLabel("Selecciona un archivo de la lista.")
        self.path_label.setWordWrap(True)
        self.path_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("Ejemplo: Banshee")
        self.type_combo = QComboBox()
        self.type_combo.addItem("Serie", "series")
        self.type_combo.addItem("Novela", "novel")
        self.type_combo.currentIndexChanged.connect(self._sync_type)
        self.season_spin = QSpinBox()
        self.season_spin.setRange(1, 99)
        self.season_check = QCheckBox("Este archivo pertenece a una temporada")
        self.season_check.setChecked(True)
        self.season_check.toggled.connect(self.season_spin.setEnabled)
        season_row = QHBoxLayout()
        season_row.addWidget(self.season_check)
        season_row.addWidget(QLabel("Número:"))
        season_row.addWidget(self.season_spin)
        season_row.addStretch()
        self.episode_spin = QSpinBox()
        self.episode_spin.setRange(0, 9999)
        self.episode_spin.setValue(0)
        self.alias_edit = QLineEdit()
        self.alias_edit.setPlaceholderText("Opcional. Ejemplo: BNS o nombre alternativo")
        self.alias_edit.setToolTip(
            "Guarda otra forma de escribir esta misma producción para reconocerla en próximos análisis."
        )

        form.addRow("Ruta del archivo:", self.path_label)
        form.addRow("Nombre correcto de la producción:", self.title_edit)
        form.addRow("¿Qué tipo de contenido es?:", self.type_combo)
        form.addRow("Temporada:", season_row)
        form.addRow("Episodio/capítulo (0 = no detectado):", self.episode_spin)
        form.addRow("Alias para aprender (opcional):", self.alias_edit)
        content_layout.addWidget(group)

        help_text = QLabel(
            "Ejemplo: para «Banshee 3x09.mkv», escribe Banshee, elige Serie, "
            "temporada 3 y episodio 9. Para una novela, selecciona Novela y no "
            "necesitas indicar temporada. Al confirmar, MediaRename guarda la "
            "corrección y la reutiliza como ejemplo de aprendizaje local. Si aparece 0, "
            "no se detectó el número: introdúcelo antes de confirmar. No necesitas "
            "rellenar Alias para que aprenda: MediaRename guarda automáticamente el título "
            "extraído del nombre original. Usa Alias solo si quieres añadir otra forma de "
            "escribir la misma producción."
        )
        help_text.setWordWrap(True)
        help_text.setObjectName("hint")
        content_layout.addWidget(help_text)
        content_layout.addStretch(1)

        scroll.setWidget(content)
        layout.addWidget(scroll, 1)

        buttons = QHBoxLayout()
        self.confirm_button = QPushButton("Guardar corrección y aprender")
        self.confirm_button.setObjectName("primary")
        self.confirm_button.clicked.connect(self._confirm)
        self.dismiss_button = QPushButton("Quitar de pendientes")
        self.dismiss_button.clicked.connect(self._dismiss)
        refresh = QPushButton("Actualizar lista")
        refresh.clicked.connect(self._refresh_and_reload)
        close = QPushButton("Cerrar")
        close.clicked.connect(self.accept)
        buttons.addWidget(self.confirm_button)
        buttons.addWidget(self.dismiss_button)
        buttons.addStretch(1)
        buttons.addWidget(refresh)
        buttons.addWidget(close)
        layout.addLayout(buttons)

        fit_dialog_to_screen(self, 1080, 700, minimum_width=520, minimum_height=400)
        self.reload()

    def _sync_type(self):
        is_series = self.type_combo.currentData() == "series"
        if not is_series:
            self.season_check.setChecked(False)
        self.season_check.setEnabled(is_series)
        self.season_spin.setEnabled(is_series and self.season_check.isChecked())

    def _refresh_and_reload(self):
        try:
            changed = refresh_pending_reviews(self.database, media_id=self.rows[0]['media_id']) if self.rows else 0
            logging.getLogger('mediarename.review').info('Actualización manual de pendientes: recalculados=%s', changed)
        except Exception:
            logging.exception('Falló recalcular pendientes al actualizar la bandeja')
        self.reload()

    def reload(self):
        self.rows = self.database.list_pending_reviews()
        self.table.setRowCount(len(self.rows))
        for index, row in enumerate(self.rows):
            season = row.get("season_number")
            episode = row.get("episode_number")
            chapter = f"T{season} · Cap. {episode}" if season is not None else (
                f"Cap. {episode}" if episode is not None else "Sin detectar"
            )
            values = [
                row["original_name"],
                row.get("title_candidate") or "Sin sugerencia",
                chapter,
                row.get("reason") or "Necesita confirmación manual",
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column == 0:
                    item.setToolTip(row["current_path"])
                self.table.setItem(index, column, item)
        self.path_label.setText("Selecciona un archivo de la lista.")
        self.title_edit.clear()
        self.alias_edit.clear()
        self.confirm_button.setEnabled(bool(self.rows))
        self.dismiss_button.setEnabled(bool(self.rows))
        if self.rows:
            self.table.selectRow(0)

    def _selected(self):
        selected = self.table.selectionModel().selectedRows()
        return self.rows[selected[0].row()] if selected else None

    def _load_selected(self):
        row = self._selected()
        if not row:
            return
        self.path_label.setText(row["current_path"])
        self.title_edit.setText(row.get("title_candidate") or "")
        kind = row.get("collection_type") or "series"
        self.type_combo.setCurrentIndex(max(0, self.type_combo.findData(
            kind if kind in {"series", "novel"} else "series"
        )))
        season = row.get("season_number")
        self.season_check.setChecked(season is not None)
        self.season_spin.setValue(max(1, season or 1))
        self.episode_spin.setValue(max(0, row.get("episode_number") or 0))
        self._sync_type()

    def _confirm(self):
        row = self._selected()
        if not row:
            QMessageBox.information(self, "Revisión", "Selecciona un archivo de la lista.")
            return
        title = self.title_edit.text().strip()
        if not title:
            QMessageBox.information(self, "Falta el título", "Escribe el nombre correcto de la serie o novela.")
            self.title_edit.setFocus()
            return
        if self.episode_spin.value() < 1:
            QMessageBox.warning(
                self,
                "Falta el episodio o capítulo",
                "MediaRename no detectó un número válido. Introduce el episodio o capítulo correcto antes de confirmar.",
            )
            self.episode_spin.setFocus()
            return
        try:
            self.database.resolve_review(
                row["review_id"],
                title=title,
                collection_type=self.type_combo.currentData(),
                season=self.season_spin.value() if self.type_combo.currentData() == "series" and self.season_check.isChecked() else None,
                episode=self.episode_spin.value(),
                save_alias=self.alias_edit.text(),
            )
            # El modelo se reconstruye desde SQLite y reevalúa los demás
            # archivos del mismo escaneo inmediatamente, sin reiniciar.
            refresh_pending_reviews(self.database, media_id=row["media_id"])
            self.reload()
        except Exception as exc:
            QMessageBox.warning(self, "No se pudo guardar la corrección", str(exc))

    def _dismiss(self):
        row = self._selected()
        if not row:
            return
        answer = QMessageBox.question(
            self,
            "Quitar de pendientes",
            "¿Quieres quitar este elemento de la bandeja? El archivo original permanecerá intacto.",
        )
        if answer == QMessageBox.Yes:
            self.database.dismiss_review(row["review_id"])
            self.reload()
