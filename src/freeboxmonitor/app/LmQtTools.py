"""Qt constants shared by the widgets taken from LiveboxMonitor."""
from enum import IntEnum

from PyQt6 import QtCore, QtGui

BOLD_FONT = QtGui.QFont()
BOLD_FONT.setBold(True)


class ItemDataRole(IntEnum):
    ExportRole = QtCore.Qt.ItemDataRole.UserRole + 1
    IconRole = QtCore.Qt.ItemDataRole.UserRole + 2
    BadgeRole = QtCore.Qt.ItemDataRole.UserRole + 3         # Display text as a badge
    UnreachableRole = QtCore.Qt.ItemDataRole.UserRole + 4   # Add an unreachable icon after the text
