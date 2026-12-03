from __future__ import annotations
import os
import sys
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from PyQt5.QtWidgets import QApplication, QMessageBox
from mediarename.data.database import Database
from mediarename.ui.main_window import MainWindow

APP_NAME = 'MediaRename'

def data_directory() -> Path:
    base = os.environ.get('LOCALAPPDATA') or os.environ.get('APPDATA')
    if base:
        return Path(base) / APP_NAME
    return Path.home() / '.local' / 'share' / APP_NAME

def configure_logging() -> Path:
    directory = data_directory() / 'logs'
    directory.mkdir(parents=True, exist_ok=True)
    log_file = directory / 'mediarename.log'
    handler = RotatingFileHandler(log_file, maxBytes=2_000_000, backupCount=3, encoding='utf-8')
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s | %(levelname)s | %(threadName)s | %(message)s',
        handlers=[handler],
        force=True,
    )
    return log_file


def main() -> int:
    log_file = configure_logging()
    logging.info('Inicio de MediaRename')
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    try:
        database = Database(data_directory() / 'mediarename.db')
        window = MainWindow(database)
        window.show()
        return app.exec_()
    except Exception as exc:
        logging.exception('Error fatal al iniciar MediaRename')
        QMessageBox.critical(None, 'Error al iniciar MediaRename',
                             f'{exc}\\n\\nRegistro técnico: {log_file}')
        return 1

if __name__ == '__main__':
    raise SystemExit(main())
