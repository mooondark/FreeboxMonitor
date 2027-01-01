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
    def __init__(self, local_name, box_name, parent=None):
        super().__init__(parent)
        self.setWindowTitle(lx("Assign device name"))
        grid = QtWidgets.QGridLayout(self)
        self._rows = []
        for row, (label, value, checked) in enumerate((("Local Name", local_name or box_name, True),
                                                       ("Freebox Name", box_name, False))):
            check = QtWidgets.QCheckBox(lx(label))
            edit = QtWidgets.QLineEdit(value)
            edit.setMinimumWidth(300)
            check.setChecked(checked)
            edit.setEnabled(checked)
            check.toggled.connect(edit.setEnabled)
            grid.addWidget(check, row, 0)
            grid.addWidget(edit, row, 1)
            self._rows.append((check, edit))
        grid.addWidget(button_box(self), 2, 0, 1, 2)

    def result_names(self):
        """(local, Freebox) names, None when unchanged. An empty local name removes it."""
        return tuple(edit.text().strip() if check.isChecked() else None for check, edit in self._rows)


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
