"""Base of the tabs which read box settings when shown and write them on request."""
from PyQt6 import QtWidgets

from freeboxmonitor.app import LmConfig
from freeboxmonitor.app.LmTableWidget import LmTableWidget
from freeboxmonitor.app.lang import lx
from freeboxmonitor.dlg.form import FormDialog


class SettingsTab(QtWidgets.QWidget):
    def __init__(self, window, name):
        super().__init__(objectName=name)
        self.window_ = window

    def make_table(self, columns, sortable=True):
        """columns: (title, width). Column 0 is hidden and holds the entry identifier."""
        table = LmTableWidget()
        table.set_columns({0: ["Key", 0, None], **{i: [lx(t), w, None] for i, (t, w) in enumerate(columns, 1)}})
        table.set_header_resize([])
        table.horizontalHeader().setStretchLastSection(True)
        table.set_standard_setup(self.window_, allow_sort=sortable)
        return table

    @staticmethod
    def fill(table, rows):
        """rows: lists of cells, each a text or a ready item."""
        table.setSortingEnabled(False)
        table.setRowCount(0)
        table.setRowCount(len(rows))
        for r, cells in enumerate(rows):
            for c, cell in enumerate(cells):
                table.setItem(r, c, QtWidgets.QTableWidgetItem(str(cell)) if isinstance(cell, (str, int)) else cell)
        table.setSortingEnabled(True)

    def button_bar(self, buttons):
        bar = QtWidgets.QHBoxLayout()
        bar.setSpacing(30)
        for label, name, action in buttons:
            button = QtWidgets.QPushButton(lx(label), objectName=name)
            button.clicked.connect(lambda _, a=action: a())
            bar.addWidget(button)
        return bar

    def decorate(self):
        LmConfig.set_tooltips(self, self.objectName())

    def form(self, title, fields, check, note=""):
        """Values entered by the user, None if cancelled."""
        dialog = FormDialog(lx(title), fields, check, self, lx(note))
        return dialog.values() if dialog.exec() else None

    def load(self):
        self.window_.tasks.run(self.read, self.show_data, self.window_.show_error)

    def write(self, work):
        """Send a change, then read the box again, whether it was accepted or not."""
        def failed(error):
            self.load()
            self.window_.show_error(error)
        self.window_.tasks.run(work, lambda _: self.load(), failed)
