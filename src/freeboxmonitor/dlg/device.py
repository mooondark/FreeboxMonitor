"""Dialogs to name and type a device."""
from PyQt6 import QtWidgets

from freeboxmonitor.api.devices import HOST_TYPES
from freeboxmonitor.app.lang import lx


def button_box(dialog):
    buttons = QtWidgets.QDialogButtonBox()
    buttons.addButton(lx("OK"), QtWidgets.QDialogButtonBox.ButtonRole.AcceptRole)
    buttons.addButton(lx("Cancel"), QtWidgets.QDialogButtonBox.ButtonRole.RejectRole)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    return buttons


class NameDialog(QtWidgets.QDialog):
    def __init__(self, name, parent=None):
        super().__init__(parent)
        self.setWindowTitle(lx("Assign device name"))
        self._edit = QtWidgets.QLineEdit(name)
        self._edit.setMinimumWidth(300)
        box = QtWidgets.QVBoxLayout(self)
        box.addWidget(self._edit)
        box.addWidget(button_box(self))

    def name(self):
        return self._edit.text().strip()


class TypeDialog(QtWidgets.QDialog):
    def __init__(self, current, parent=None):
        super().__init__(parent)
        self.setWindowTitle(lx("Assign a device type"))
        self._combo = QtWidgets.QComboBox()
        for host_type in HOST_TYPES:
            self._combo.addItem(lx(host_type), host_type)
        if current not in HOST_TYPES:
            self._combo.addItem(lx(current), current)
        self._combo.setCurrentIndex(self._combo.findData(current))
        box = QtWidgets.QVBoxLayout(self)
        box.addWidget(self._combo)
        box.addWidget(button_box(self))

    def host_type(self):
        return self._combo.currentData()
