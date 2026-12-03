from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox, QAbstractItemView)
from mediarename.core.organizer import Organizer


class OrganizerDialog(QDialog):
    def __init__(self, database, parent=None):
        super().__init__(parent)
        self.database = database
        self.organizer = Organizer(database)
        self.job_id = database.get_latest_completed_scan_id()
        self.plan = []
        self.setWindowTitle('Simulación y organización segura')
        self.resize(1180, 650)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel('Revisa todas las rutas propuestas. No se mueve ningún archivo hasta confirmar.'))
        self.summary = QLabel('')
        layout.addWidget(self.summary)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(['Clasificación', 'Origen', 'Destino propuesto', 'Motivo'])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        layout.addWidget(self.table, 1)
        buttons = QHBoxLayout()
        self.refresh_button = QPushButton('Actualizar simulación')
        self.refresh_button.clicked.connect(self.refresh)
        self.execute_button = QPushButton('Confirmar y mover archivos')
        self.execute_button.setObjectName('primary')
        self.execute_button.clicked.connect(self.execute)
        close_button = QPushButton('Cerrar'); close_button.clicked.connect(self.reject)
        buttons.addWidget(self.refresh_button); buttons.addStretch(1)
        buttons.addWidget(self.execute_button); buttons.addWidget(close_button)
        layout.addLayout(buttons)
        self.refresh()

    def refresh(self):
        if not self.job_id:
            self.plan = []
            self.summary.setText('No existe un análisis completado. Analiza una carpeta primero.')
            self.execute_button.setEnabled(False)
            self.table.setRowCount(0)
            return
        self.plan = self.organizer.build_plan(self.job_id)
        errors = self.organizer.validate_plan(self.plan)
        self.table.setRowCount(len(self.plan))
        counts = {'organizado': 0, 'pendiente': 0, 'conflicto': 0}
        for row, item in enumerate(self.plan):
            counts[item.category] = counts.get(item.category, 0) + 1
            for col, value in enumerate((item.category, item.source, item.destination, item.reason)):
                cell = QTableWidgetItem(str(value))
                if col in (1, 2): cell.setToolTip(str(value))
                self.table.setItem(row, col, cell)
        self.summary.setText(f"Listos para organizar: {counts['organizado']} · Ya organizados, se omiten: {self.organizer.skipped_already_organized} · A revisión: {counts['pendiente']} · Conflictos internos: {counts['conflicto']} · Bloqueos detectados: {len(errors)}")
        self.execute_button.setEnabled(bool(self.plan) and not errors)
        if not self.plan and self.organizer.skipped_already_organized:
            self.summary.setText(self.summary.text() + ' · No hay movimientos necesarios.')

    def execute(self):
        errors = self.organizer.validate_plan(self.plan)
        if errors:
            QMessageBox.warning(self, 'Organización bloqueada', '\n'.join(errors[:20]))
            self.refresh(); return
        answer = QMessageBox.question(self, 'Confirmar movimientos',
            f'Se moverán {len(self.plan)} archivos según la simulación. No se sobrescribirá ningún destino. ¿Continuar?',
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if answer != QMessageBox.Yes:
            return
        moved, failures = self.organizer.execute(self.plan)
        message = f'Movimientos completados y verificados: {moved}.'
        if failures:
            message += '\n\nIncidencias:\n' + '\n'.join(failures[:20])
        QMessageBox.information(self, 'Resultado de organización', message)
        self.refresh()
