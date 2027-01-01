"""Settings expected by the widgets taken from LiveboxMonitor."""
import json
import os

from PyQt6 import QtCore, QtGui, QtWidgets

from freeboxmonitor.app.LmTheme import LmTheme, STYLE_MODERN, SCHEME_SYSTEM
from freeboxmonitor.app.LmIcons import LmIcon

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

    @staticmethod
    def load():
        try:
            with open(CONFIG_FILE, encoding="utf-8") as f:
                LmConf.SidebarCollapsed = bool(json.load(f).get("SidebarCollapsed", False))
        except (OSError, ValueError, AttributeError):
            pass    # Only cosmetic settings: defaults apply

    @staticmethod
    def save():
        os.makedirs(CONFIG_DIR, exist_ok=True)
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump({"SidebarCollapsed": LmConf.SidebarCollapsed}, f)


def set_application_style():
    global LIST_HEADER_FONT, LIST_LINE_FONT
    LIST_HEADER_FONT = QtGui.QFont()
    LIST_HEADER_FONT.setBold(True)
    LIST_LINE_FONT = QtGui.QFont()
    QtWidgets.QApplication.setStyle(QtWidgets.QStyleFactory.create("Fusion"))
    LmTheme.apply(STYLE_MODERN, SCHEME_SYSTEM)
    LmIcon.load()
    LmIcon.AppIconPixmap = LmTheme.svg_pixmap("router", "accent", 64)


def header_height():
    return LmConf.ListHeaderHeight + 5


def set_tooltips(qt_object, key):
    LmTheme.decorate_buttons(qt_object, key)
