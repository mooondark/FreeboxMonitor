"""Read-only IPv6 and DNS views of the devices."""
from PyQt6 import QtWidgets

from freeboxmonitor.app.LmTableWidget import LmTableWidget
from freeboxmonitor.app.lang import lx


class TableDialog(QtWidgets.QDialog):
    def __init__(self, app, title, headers, rows, note=""):
        super().__init__(app)
        self.setWindowTitle(title)
        self.resize(900, 500)
        table = LmTableWidget()
        table.set_columns({i: [lx(h), 220, None] for i, h in enumerate(headers)})
        table.set_header_resize([len(headers) - 1])
        table.set_standard_setup(app, allow_sort=False)
        table.setRowCount(len(rows))
        for r, values in enumerate(rows):
            for c, value in enumerate(values):
                table.setItem(r, c, QtWidgets.QTableWidgetItem(value))
        table.setSortingEnabled(True)
        box = QtWidgets.QVBoxLayout(self)
        if note:
            box.addWidget(QtWidgets.QLabel(note, wordWrap=True))
        box.addWidget(table)
