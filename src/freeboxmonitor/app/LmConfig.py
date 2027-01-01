"""Settings expected by the widgets taken from LiveboxMonitor."""
import json
import os

from PyQt6 import QtCore, QtGui, QtWidgets

from freeboxmonitor.app.LmTheme import LmTheme, STYLE_MODERN, SCHEME_SYSTEM
from freeboxmonitor.app.LmIcons import LmIcon
from freeboxmonitor.app import lang

CONFIG_DIR = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~/.config"), "FreeboxMonitor")
CONFIG_FILE = os.path.join(CONFIG_DIR, "Config.txt")
LIST_STYLESHEET = ""
LIST_HEADER_STYLESHEET = ""
LIST_HEADER_FONT = None
LIST_LINE_FONT = None


class LmConf:
    CsvDelimiter = ";"
    ListLineHeight = 30
    ListHeaderHeight = 25
    SidebarCollapsed = False
    MapPositions = {}       # Node id: [parent id, x, y] relative to the parent

    @staticmethod
    def load():
        try:
            with open(CONFIG_FILE, encoding="utf-8") as f:
                data = json.load(f)
            LmConf.SidebarCollapsed = bool(data.get("SidebarCollapsed", False))
            positions = data.get("MapPositions")
            if isinstance(positions, dict):     # The file can be edited by hand
                LmConf.MapPositions = {i: p for i, p in positions.items() if isinstance(p, list) and len(p) == 3
                                       and all(isinstance(v, (int, float)) for v in p[1:])}
        except (OSError, ValueError, AttributeError):
            pass    # Only cosmetic settings: defaults apply

    @staticmethod
    def save():
        os.makedirs(CONFIG_DIR, exist_ok=True)
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump({"SidebarCollapsed": LmConf.SidebarCollapsed, "MapPositions": LmConf.MapPositions}, f)


_qt_translator = None


def translate_qt():
    """Qt's own texts (Yes, No, Cancel...) are not in lang.py: load the French ones shipped with Qt."""
    global _qt_translator
    app = QtWidgets.QApplication.instance()
    if _qt_translator:      # Called again with each new style: never stack them
        app.removeTranslator(_qt_translator)
        _qt_translator = None
    if lang.language != "FR":
        return None
    translator = QtCore.QTranslator(app)
    if not translator.load("qtbase_fr", QtCore.QLibraryInfo.path(QtCore.QLibraryInfo.LibraryPath.TranslationsPath)):
        return None
    app.installTranslator(translator)
    _qt_translator = translator
    return translator


def set_application_style():
    global LIST_HEADER_FONT, LIST_LINE_FONT
    LIST_HEADER_FONT = QtGui.QFont()
    LIST_HEADER_FONT.setBold(True)
    LIST_LINE_FONT = QtGui.QFont()
    QtWidgets.QApplication.setStyle(QtWidgets.QStyleFactory.create("Fusion"))
    LmTheme.apply(STYLE_MODERN, SCHEME_SYSTEM)
    LmIcon.load()
    LmIcon.AppIconPixmap = LmTheme.svg_pixmap("router", "accent", 64)
    translate_qt()


def header_height():
    return LmConf.ListHeaderHeight + 5


def set_tooltips(qt_object, key):
    LmTheme.decorate_buttons(qt_object, key)
