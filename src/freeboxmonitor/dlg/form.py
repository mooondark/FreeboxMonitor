"""A small input form which only closes when its values are valid."""
from PyQt6 import QtWidgets

from freeboxmonitor.app.lang import lx
from freeboxmonitor.dlg.device import button_box


class Raw(str):
    """A text where leading and trailing spaces matter."""


class Password(Raw):
    """A value typed masked."""


class FormDialog(QtWidgets.QDialog):
    """fields: (label, value[, choices]). A bool gives a check box, choices a combo box."""
    def __init__(self, title, fields, check, parent=None, note=""):
        super().__init__(parent)
        self.setWindowTitle(title)
        self._check = check
        self._widgets, self._raw = [], []
        layout = QtWidgets.QFormLayout(self)
        if note:
            layout.addRow(QtWidgets.QLabel(note, wordWrap=True))
        for label, value, *choices in fields:
            if choices:
                widget = QtWidgets.QComboBox()
                widget.addItems(choices[0])
                widget.setCurrentText(value)
            elif isinstance(value, bool):
                widget = QtWidgets.QCheckBox()
                widget.setChecked(value)
            else:
                widget = QtWidgets.QLineEdit(str(value))
                widget.setMinimumWidth(280)
                if isinstance(value, Password):
                    widget.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
            self._widgets.append(widget)
            self._raw.append(isinstance(value, Raw))
            layout.addRow(lx(label), widget)
        self._error = QtWidgets.QLabel()
        layout.addRow(self._error)
        layout.addRow(button_box(self))

    def values(self):
        return [w.currentText() if isinstance(w, QtWidgets.QComboBox)
                else w.isChecked() if isinstance(w, QtWidgets.QCheckBox) else w.text() if raw else w.text().strip()
                for w, raw in zip(self._widgets, self._raw)]

    def set_values(self, values):
        for widget, value in zip(self._widgets, values):
            if isinstance(widget, QtWidgets.QComboBox):
                widget.setCurrentText(value)
            elif isinstance(widget, QtWidgets.QCheckBox):
                widget.setChecked(value)
            else:
                widget.setText(str(value))

    def accept(self):
        error = self._check(self.values())
        if error:
            self._error.setText(lx(error))
        else:
            super().accept()
