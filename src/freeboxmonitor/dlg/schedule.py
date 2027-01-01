"""Weekly Wi-Fi schedule: one row per day, slot 0 is Monday 00:00."""
from PyQt6 import QtCore, QtGui, QtWidgets

from freeboxmonitor.app.lang import lx
from freeboxmonitor.dlg.device import button_box

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


class ScheduleDialog(QtWidgets.QDialog):
    def __init__(self, enabled, mapping, parent=None):
        super().__init__(parent)
        self.setWindowTitle(lx("Wi-Fi schedule"))
        self._slots = len(mapping) // 7
        self._enabled = QtWidgets.QCheckBox(lx("Enable the schedule"))
        self._enabled.setChecked(enabled)

        grid = self.grid = QtWidgets.QTableWidget(7, self._slots)
        grid.setVerticalHeaderLabels([lx(d) for d in DAYS])
        grid.setHorizontalHeaderLabels([f"{i * 24 // self._slots:02d}" if i % 2 == 0 else "" for i in range(self._slots)])
        grid.horizontalHeader().setMinimumSectionSize(16)
        grid.horizontalHeader().setDefaultSectionSize(20)
        grid.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        for i, state in enumerate(mapping):
            cell = QtWidgets.QTableWidgetItem()
            self._paint(cell, state)
            grid.setItem(i // self._slots, i % self._slots, cell)

        bar = QtWidgets.QHBoxLayout()
        for label, state in (("Wi-Fi on", "on"), ("Wi-Fi off", "off")):
            button = QtWidgets.QPushButton(lx(label))
            button.clicked.connect(lambda _, s=state: self.set_selection(s))
            bar.addWidget(button)
        bar.addStretch(1)
        bar.addWidget(button_box(self))

        box = QtWidgets.QVBoxLayout(self)
        box.addWidget(QtWidgets.QLabel(lx("Select time slots, then choose their state.")))
        box.addWidget(self._enabled)
        box.addWidget(grid)
        box.addLayout(bar)
        self.resize(1120, 380)

    def _paint(self, cell, state):
        cell.setData(QtCore.Qt.ItemDataRole.UserRole, state)
        cell.setText("●" if state == "on" else "")
        cell.setTextAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        cell.setForeground(QtGui.QColor("#2e8b57"))

    def set_selection(self, state):
        for cell in self.grid.selectedItems():
            self._paint(cell, state)
        self.grid.clearSelection()

    def enabled(self):
        return self._enabled.isChecked()

    def mapping(self):
        return [self.grid.item(i // self._slots, i % self._slots).data(QtCore.Qt.ItemDataRole.UserRole)
                for i in range(7 * self._slots)]
