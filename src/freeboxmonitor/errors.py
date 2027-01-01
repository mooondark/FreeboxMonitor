"""Last resort for unexpected errors: without it PyQt closes the application without a word."""
import logging
import logging.handlers
import os
import sys

from PyQt6 import QtWidgets

from freeboxmonitor.app import LmConfig
from freeboxmonitor.app.LmTools import log
from freeboxmonitor.app.lang import lx


def log_to_file():
    """The windowed launcher has no console: keep the log next to the settings."""
    handlers = [logging.StreamHandler()] if sys.stderr else []
    try:
        os.makedirs(LmConfig.CONFIG_DIR, exist_ok=True)
        handlers.append(logging.handlers.RotatingFileHandler(
            os.path.join(LmConfig.CONFIG_DIR, "log.txt"), maxBytes=500_000, backupCount=1, encoding="utf-8"))
    except OSError:
        pass        # No log file is no reason not to start
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", handlers=handlers)


def install():
    showing = []

    def hook(kind, value, trace):
        log.error("Unexpected error", exc_info=(kind, value, trace))
        if showing:         # A repeating error must not pile up boxes
            return
        showing.append(True)
        try:
            QtWidgets.QMessageBox.critical(None, "Freebox Monitor",
                                           f"{lx('Unexpected error')} : {kind.__name__}: {value}")
        finally:
            showing.clear()

    sys.excepthook = hook
