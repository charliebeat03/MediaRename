from __future__ import annotations
from pathlib import Path
from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QTableWidget,
    QTableWidgetItem, QHeaderView, QPushButton, QFileDialog, QMessageBox,
    QLabel, QFormLayout, QLineEdit, QComboBox, QSpinBox)


class MissingEpisodesDialog(QDialog):
    """Consulta huecos, registra totales conocidos y exporta TXT."""
    def __init__(self, database, parent=None):
        super().__init__(parent)
        self.database = database
        self.report = []
        self.setWindowTitle('Capítulos faltantes')
        self.resize(900, 560)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel('Solo se informan huecos internos. Los episodios finales se comprueban únicamente cuando registras el total esperado.'))
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(['Colección', 'Tipo', 'Temporada', 'Detectados', 'Faltantes'])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        layout.addWidget(self.table, 1)
        form = QFormLayout()
        self.title_edit = QLineEdit()
        self.type_combo = QComboBox(); self.type_combo.addItem('Serie', 'series'); self.type_combo.addItem('Novela', 'novel')
        self.season_spin = QSpinBox(); self.season_spin.setRange(0, 99)
        self.total_spin = QSpinBox(); self.total_spin.setRange(1, 99999); self.total_spin.setValue(100)
        form.addRow('Colección:', self.title_edit); form.addRow('Tipo:', self.type_combo)
        form.addRow('Temporada (series):', self.season_spin); form.addRow('Total esperado:', self.total_spin)
        layout.addLayout(form)
        buttons = QHBoxLayout()
        save = QPushButton('Guardar total esperado'); save.clicked.connect(self._save_expected)
        refresh = QPushButton('Actualizar'); refresh.clicked.connect(self.reload)
        export = QPushButton('Exportar TXT…'); export.clicked.connect(self._export)
        close = QPushButton('Cerrar'); close.clicked.connect(self.accept)
        buttons.addWidget(save); buttons.addWidget(refresh); buttons.addStretch(1); buttons.addWidget(export); buttons.addWidget(close)
        layout.addLayout(buttons)
        self.type_combo.currentIndexChanged.connect(self._type_changed)
        self._type_changed(); self.reload()

    def _type_changed(self):
        self.season_spin.setEnabled(self.type_combo.currentData() == 'series')

    def reload(self):
        self.report = self.database.get_missing_episode_report()
        self.table.setRowCount(len(self.report))
        for row_index, item in enumerate(self.report):
            kind = 'Serie' if item['collection_type'] == 'series' else 'Novela'
            season = f"T{item['season']}" if item['season'] is not None else '—'
            found = ', '.join(map(str, item['episodes'])) or '—'
            missing = ', '.join(map(str, item['missing'])) or 'Ninguno'
            for col, value in enumerate((item['title'], kind, season, found, missing)):
                self.table.setItem(row_index, col, QTableWidgetItem(str(value)))

    def _save_expected(self):
        try:
            self.database.save_expected_total(self.title_edit.text(), self.type_combo.currentData(),
                self.season_spin.value() if self.type_combo.currentData() == 'series' else None,
                self.total_spin.value())
            self.reload()
            QMessageBox.information(self, 'Total guardado', 'Se guardó el total esperado. No se modificó ningún archivo.')
        except Exception as exc:
            QMessageBox.warning(self, 'No se pudo guardar', str(exc))

    def _export(self):
        path, _ = QFileDialog.getSaveFileName(self, 'Exportar capítulos faltantes', 'capitulos_faltantes.txt', 'Archivo de texto (*.txt)')
        if not path:
            return
        try:
            count = self.database.export_missing_episodes_txt(Path(path))
            QMessageBox.information(self, 'Exportación completada', f'Se exportaron {count} colecciones con faltantes.')
        except Exception as exc:
            QMessageBox.critical(self, 'Error de exportación', str(exc))
