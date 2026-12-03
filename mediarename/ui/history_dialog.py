from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox, QAbstractItemView)
from mediarename.core.organizer import Organizer


class HistoryDialog(QDialog):
    def __init__(self, database, parent=None):
        super().__init__(parent)
        self.database = database
        self.organizer = Organizer(database)
        self.setWindowTitle('Historial y recuperación')
        self.resize(1180, 620)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel('Historial de movimientos, reversiones e incidencias. La recuperación no elimina ni reemplaza archivos.'))
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(['ID', 'Tipo', 'Estado', 'Origen', 'Destino', 'Fecha', 'Detalle'])
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        layout.addWidget(self.table, 1)
        buttons = QHBoxLayout()
        self.recover_button = QPushButton('Recuperar operaciones interrumpidas')
        self.recover_button.clicked.connect(self.recover)
        self.undo_button = QPushButton('Revertir movimiento seleccionado')
        self.undo_button.clicked.connect(self.undo)
        refresh = QPushButton('Actualizar'); refresh.clicked.connect(self.refresh)
        close = QPushButton('Cerrar'); close.clicked.connect(self.accept)
        buttons.addWidget(self.recover_button); buttons.addWidget(self.undo_button); buttons.addStretch(1)
        buttons.addWidget(refresh); buttons.addWidget(close)
        layout.addLayout(buttons)
        self.refresh()

    def refresh(self):
        rows = self.database.list_file_operations()
        self.table.setRowCount(len(rows))
        for r, item in enumerate(rows):
            values = [item['id'], item['operation_type'], item['status'], item['source_path'],
                      item['destination_path'], item['created_at'], item['error_message'] or item.get('latest_detail') or '']
            for c, value in enumerate(values):
                cell = QTableWidgetItem(str(value))
                if c in (3, 4, 6): cell.setToolTip(str(value))
                self.table.setItem(r, c, cell)
        self.undo_button.setEnabled(bool(rows))

    def _selected_operation_id(self):
        row = self.table.currentRow()
        if row < 0: return None
        return int(self.table.item(row, 0).text())

    def undo(self):
        operation_id = self._selected_operation_id()
        if operation_id is None: return
        answer = QMessageBox.question(self, 'Confirmar reversión',
            'Se intentará devolver el archivo a su ruta original. Si esa ruta está ocupada, la operación se bloqueará. ¿Continuar?',
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if answer != QMessageBox.Yes: return
        ok, message = self.organizer.reverse(operation_id)
        (QMessageBox.information if ok else QMessageBox.warning)(self, 'Reversión', message)
        self.refresh()

    def recover(self):
        messages = self.organizer.recover_interrupted()
        if not messages:
            messages = ['No hay operaciones interrumpidas pendientes de reconciliación.']
        QMessageBox.information(self, 'Recuperación', '\n'.join(messages[:30]))
        self.refresh()
