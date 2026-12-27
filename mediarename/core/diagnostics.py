"""Registro técnico persistente de MediaRename para diagnosticar escaneos y aprendizaje."""
from __future__ import annotations

import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path


def configure_diagnostics(database_path: str | Path) -> Path:
    """Configura un log detallado y rotativo, sin llenar el disco indefinidamente."""
    if os.environ.get("LOCALAPPDATA"):
        base = Path(os.environ["LOCALAPPDATA"]) / "MediaRename" / "logs"
    else:
        base = Path(database_path).parent / "logs"
    base.mkdir(parents=True, exist_ok=True)
    logfile = base / "mediarename.log"
    logger = logging.getLogger("mediarename")
    logger.setLevel(logging.DEBUG)
    logger.propagate = False
    if not any(getattr(handler, "baseFilename", None) == str(logfile.resolve()) for handler in logger.handlers):
        handler = RotatingFileHandler(logfile, maxBytes=5 * 1024 * 1024, backupCount=4, encoding="utf-8")
        handler.setLevel(logging.DEBUG)
        handler.setFormatter(logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(name)s | %(threadName)s | %(message)s"
        ))
        logger.addHandler(handler)
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    if not any(getattr(handler, "baseFilename", None) == str(logfile.resolve()) for handler in root.handlers):
        root_handler = RotatingFileHandler(logfile, maxBytes=5 * 1024 * 1024, backupCount=4, encoding="utf-8")
        root_handler.setLevel(logging.INFO)
        root_handler.setFormatter(logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(name)s | %(threadName)s | %(message)s"
        ))
        root.addHandler(root_handler)
    logging.getLogger("mediarename").info("Diagnóstico iniciado. Log=%s", logfile)
    return logfile


def get_logger(component: str):
    return logging.getLogger("mediarename." + component)
