"""Temporary Wi-Fi keys. A plain table on purpose: keys are shown, never exported."""
import io
import re

import segno
from PyQt6 import QtGui, QtWidgets

from freeboxmonitor.api.box import wifi_qr
from freeboxmonitor.app.lang import lx


def params(entry):
    return entry.get("params", entry)


class QrDialog(QtWidgets.QDialog):
    """Code to scan to join the Wi-Fi with a guest key. The picture holds the key: saved only on request."""
    def __init__(self, ssid, hidden, guest, key, parent=None):
        super().__init__(parent)
        self.setWindowTitle(lx("Wi-Fi QR code"))
        self.ssid, self.guest, self.text = ssid, guest, wifi_qr(ssid, key, hidden)
        png = io.BytesIO()
        code = segno.make(self.text.encode(), error="m", micro=False)     # UTF-8, which phones expect
        code.save(png, kind="png", scale=8, border=4)
        self._png = png.getvalue()
        picture = QtGui.QPixmap()
        picture.loadFromData(self._png)
        self.image = QtWidgets.QLabel()
        self.image.setPixmap(picture)

        bar = QtWidgets.QHBoxLayout()
        for label, action in (("Save as PNG...", self.save), ("Close", self.reject)):
            button = QtWidgets.QPushButton(lx(label))
            button.clicked.connect(lambda _, a=action: a())
            bar.addWidget(button)
        box = QtWidgets.QVBoxLayout(self)
        box.addWidget(QtWidgets.QLabel(f"{guest} - {ssid}"))
        box.addWidget(self.image)
        box.addLayout(bar)

    def save(self):
        name = re.sub(r'[\\/:*?"<>|]', "_", self.guest)
        path = QtWidgets.QFileDialog.getSaveFileName(self, lx("Save File"), f"wifi-{name}.png", "*.png")[0]
        if not path:
            return
        try:
            with open(path, "wb") as f:
                f.write(self._png)
        except OSError as e:
            QtWidgets.QMessageBox.critical(self, lx("Error"), str(e))


class GuestDialog(QtWidgets.QDialog):
    def __init__(self, keys, on_add, on_delete, on_show, parent=None):
        super().__init__(parent)
        self.setWindowTitle(lx("Guest access"))
        self.resize(640, 320)
        table = self.table = QtWidgets.QTableWidget(len(keys), 4)
        table.setHorizontalHeaderLabels([lx("Name"), lx("Key"), lx("Access"), lx("QR code")])
        table.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.ResizeMode.Stretch)
        table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        for row, entry in enumerate(keys):
            guest = params(entry)
            for col, value in enumerate((guest.get("description", ""), guest.get("key", ""),
                                         lx(guest.get("access_type", "")))):
                table.setItem(row, col, QtWidgets.QTableWidgetItem(value))
            button = QtWidgets.QPushButton(lx("Show"))
            button.setAutoDefault(False)    # Enter stays on the dialog buttons
            button.clicked.connect(lambda _, e=entry: on_show(e))
            table.setCellWidget(row, 3, button)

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
