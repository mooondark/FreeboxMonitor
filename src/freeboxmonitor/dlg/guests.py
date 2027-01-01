"""Temporary Wi-Fi keys. A plain table on purpose: keys are shown, never exported."""
from PyQt6 import QtWidgets

from freeboxmonitor.app.lang import lx


class GuestDialog(QtWidgets.QDialog):
    def __init__(self, keys, on_add, on_delete, parent=None):
        super().__init__(parent)
        self.setWindowTitle(lx("Guest access"))
        self.resize(640, 320)
        table = self.table = QtWidgets.QTableWidget(len(keys), 3)
        table.setHorizontalHeaderLabels([lx("Name"), lx("Key"), lx("Access")])
        table.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.ResizeMode.Stretch)
        table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        for row, entry in enumerate(keys):
            params = entry.get("params", entry)
            for col, value in enumerate((params.get("description", ""), params.get("key", ""),
                                         lx(params.get("access_type", "")))):
                table.setItem(row, col, QtWidgets.QTableWidgetItem(value))

        def delete():
            rows = table.selectionModel().selectedRows()
            if rows:
                self.accept()
                on_delete(keys[rows[0].row()])

        def add():
            self.accept()
            on_add()

        bar = QtWidgets.QHBoxLayout()
        for label, action in (("Add...", add), ("Delete", delete), ("Close", self.reject)):
            button = QtWidgets.QPushButton(lx(label))
            button.clicked.connect(lambda _, a=action: a())
            bar.addWidget(button)
        box = QtWidgets.QVBoxLayout(self)
        box.addWidget(table)
        box.addLayout(bar)
