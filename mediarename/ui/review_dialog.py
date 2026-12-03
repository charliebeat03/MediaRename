from __future__ import annotations
from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QHeaderView, QFormLayout, QLineEdit, QComboBox, QSpinBox, QCheckBox, QPushButton,
    QMessageBox, QLabel, QAbstractItemView)


class ReviewDialog(QDialog):
    """Centro de revisión manual. Solo actualiza metadatos; nunca toca archivos físicos."""
    def __init__(self, database, parent=None):
        super().__init__(parent)
        self.database = database
        self.rows = []
        self.setWindowTitle('Centro de revisión')
        self.resize(1050, 650)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel('Selecciona un archivo pendiente, corrige sus datos y confirma la identificación.'))
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(['Archivo', 'Título candidato', 'Temporada', 'Episodio', 'Motivo'])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.itemSelectionChanged.connect(self._load_selected)
        layout.addWidget(self.table, 1)
        form = QFormLayout()
        self.path_label = QLabel('—'); self.path_label.setWordWrap(True)
        self.title_edit = QLineEdit()
        self.type_combo = QComboBox(); self.type_combo.addItem('Serie', 'series'); self.type_combo.addItem('Novela', 'novel')
        self.season_spin = QSpinBox(); self.season_spin.setRange(0, 99); self.season_spin.setSpecialValueText('No aplica')
        self.season_check = QCheckBox('Tiene temporada'); self.season_check.setChecked(True)
        self.season_check.toggled.connect(self.season_spin.setEnabled)
        season_row = QHBoxLayout(); season_row.addWidget(self.season_check); season_row.addWidget(self.season_spin)
        self.episode_spin = QSpinBox(); self.episode_spin.setRange(1, 9999); self.episode_spin.setValue(1)
        self.alias_edit = QLineEdit(); self.alias_edit.setPlaceholderText('Opcional: alias confirmado (ej. LCP)')
        form.addRow('Archivo:', self.path_label); form.addRow('Título:', self.title_edit)
        form.addRow('Tipo:', self.type_combo); form.addRow('Temporada:', season_row)
        form.addRow('Episodio/capítulo:', self.episode_spin); form.addRow('Guardar alias:', self.alias_edit)
        layout.addLayout(form)
        buttons = QHBoxLayout()
        self.confirm_button = QPushButton('Confirmar identificación'); self.confirm_button.clicked.connect(self._confirm)
        self.dismiss_button = QPushButton('Descartar revisión'); self.dismiss_button.clicked.connect(self._dismiss)
        refresh = QPushButton('Actualizar'); refresh.clicked.connect(self.reload)
        close = QPushButton('Cerrar'); close.clicked.connect(self.accept)
        buttons.addWidget(self.confirm_button); buttons.addWidget(self.dismiss_button); buttons.addStretch(1)
        buttons.addWidget(refresh); buttons.addWidget(close); layout.addLayout(buttons)
        self.reload()

    def reload(self):
        self.rows = self.database.list_pending_reviews()
        self.table.setRowCount(len(self.rows))
        for index, row in enumerate(self.rows):
            values = [row['original_name'], row.get('title_candidate') or '',
                      row.get('season_number') if row.get('season_number') is not None else '—',
                      row.get('episode_number') if row.get('episode_number') is not None else '—',
                      row.get('reason') or '']
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column == 0: item.setToolTip(row['current_path'])
                self.table.setItem(index, column, item)
        self.path_label.setText('—'); self.title_edit.clear(); self.alias_edit.clear()
        self.confirm_button.setEnabled(bool(self.rows)); self.dismiss_button.setEnabled(bool(self.rows))

    def _selected(self):
        selected = self.table.selectionModel().selectedRows()
        return self.rows[selected[0].row()] if selected else None

    def _load_selected(self):
        row = self._selected()
        if not row: return
        self.path_label.setText(row['current_path'])
        self.title_edit.setText(row.get('title_candidate') or '')
        kind = row.get('collection_type') or 'series'
        self.type_combo.setCurrentIndex(max(0, self.type_combo.findData(kind if kind in {'series','novel'} else 'series')))
        season = row.get('season_number')
        self.season_check.setChecked(season is not None)
        self.season_spin.setValue(season or 0)
        self.episode_spin.setValue(row.get('episode_number') or 1)

    def _confirm(self):
        row = self._selected()
        if not row:
            QMessageBox.information(self, 'Revisión', 'Selecciona un archivo.'); return
        try:
            self.database.resolve_review(row['review_id'], title=self.title_edit.text(),
                collection_type=self.type_combo.currentData(),
                season=self.season_spin.value() if self.season_check.isChecked() else None,
                episode=self.episode_spin.value(), save_alias=self.alias_edit.text())
            self.reload()
        except Exception as exc:
            QMessageBox.warning(self, 'No se pudo confirmar', str(exc))

    def _dismiss(self):
        row = self._selected()
        if not row: return
        answer = QMessageBox.question(self, 'Descartar revisión',
            '¿Quieres quitar este elemento de la lista de pendientes? El archivo no se eliminará.')
        if answer == QMessageBox.Yes:
            self.database.dismiss_review(row['review_id'])
            self.reload()
