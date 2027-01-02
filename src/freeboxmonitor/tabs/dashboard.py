"""Dashboard tab: the network at a glance."""
import datetime
import time

from PyQt6 import QtCore, QtWidgets

from freeboxmonitor.api import box, monitor
from freeboxmonitor.api.session import FreeboxError
from freeboxmonitor.app import LmTools
from freeboxmonitor.app.LmTheme import LmTheme
from freeboxmonitor.app.lang import lx
from freeboxmonitor.tabs import chart
from freeboxmonitor.tabs.common import selected_id
from freeboxmonitor.tabs.settings import SettingsTab

TAB_NAME = "dashboardTab"
RELOAD_MS = 60_000
# Icon and color of each tile, the color of a state being chosen when shown
TILE_ICONS = {"internet": ("globe", None), "fibre": ("fiber", None), "devices": ("monitor", "muted"),
              "new": ("circle-plus", "warn"), "calls": ("phone", "error")}


class DashboardTab(SettingsTab):
    def __init__(self, window):
        super().__init__(window, TAB_NAME)
        self._loading = False
        self.connection = {}
        self.fibre = {}
        self.wifi = []
        layout = QtWidgets.QVBoxLayout(self)

        tiles = QtWidgets.QHBoxLayout()
        self.tiles, self.icons = {}, {}
        for key, title in (("internet", "Internet"), ("fibre", "Fibre"), ("devices", "Active devices"),
                           ("new", "New devices"), ("calls", "Missed calls"), ("wifi", "Wi-Fi")):
            group = QtWidgets.QGroupBox(lx(title), objectName="tile")
            label = self.tiles[key] = QtWidgets.QLabel("?", wordWrap=True)
            if key in ("internet", "devices", "new", "calls"):
                label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
            content = QtWidgets.QVBoxLayout(group)
            corner = QtWidgets.QGridLayout()       # The icon shares the cell, without pushing the text aside
            corner.addWidget(label, 0, 0)
            content.addLayout(corner)
            if key in TILE_ICONS:
                self.icons[key] = QtWidgets.QLabel()
                corner.addWidget(self.icons[key], 0, 0, QtCore.Qt.AlignmentFlag.AlignTop | QtCore.Qt.AlignmentFlag.AlignRight)
            if key == "wifi":       # One widget per network, each with its own tooltip
                self.wifi_grid = QtWidgets.QGridLayout()
                self.wifi_grid.setColumnStretch(0, 1)       # The second column sits against the right edge
                content.addLayout(self.wifi_grid)
            tiles.addWidget(group, 1)
        layout.addLayout(tiles)
        self.show_icons()

        layout.addWidget(QtWidgets.QLabel(lx("Internet rate, last hour")))
        self.chart = chart.new_chart()
        layout.addWidget(self.chart, 2)

        self.top = self.make_table([("Name", 130), ("Rx", 75), ("Tx", 75)], sortable=False)
        self.events = self.make_table([("Time", 65), ("Name", 115), ("Event", 100)], sortable=False)
        self.new = self.make_table([("Name", 160), ("First connection", 140)], sortable=False)
        self.versions = self.make_table([("Name", 160), ("Firmware", 90)], sortable=False)
        tables = QtWidgets.QGridLayout()
        for column, (title, table) in enumerate((("Most active (Wi-Fi)", self.top), ("Latest events", self.events),
                                                 ("New devices (7 days)", self.new), ("Firmware versions", self.versions))):
            heading = QtWidgets.QLabel(lx(title), objectName="tableTitle", alignment=QtCore.Qt.AlignmentFlag.AlignCenter)
            tables.addWidget(heading, 0, column)
            tables.addWidget(table, 1, column)
        layout.addLayout(tables, 2)
        for table in (self.top, self.events, self.new):
            table.doubleClicked.connect(lambda _, t=table: window.show_device_info(selected_id(t)))

        self._timer = QtCore.QTimer(self, interval=RELOAD_MS)
        self._timer.timeout.connect(lambda: self.isVisible() and self.load())
        self._timer.start()

    def load(self):
        if self._loading:
            return      # The box is slow: do not pile up reads in front of the device refresh
        self._loading = True
        self.window_.tasks.run(self.read, self.show_data, self.load_failed)

    def load_failed(self, error):
        self._loading = False
        self.window_.show_status(str(error))

    def read(self):
        session = self.window_.session
        midnight = datetime.datetime.combine(datetime.date.today(), datetime.time()).timestamp()
        parts = {"internet": lambda: monitor.internet(session), "history": lambda: monitor.history(session, "net", 3600),
                 "calls": lambda: monitor.missed_calls(session, midnight), "wifi": lambda: box.wifi_status(session),
                 "versions": lambda: monitor.versions(session)}
        data = {}
        for name, read in parts.items():
            try:
                data[name] = read()
            except Exception as e:      # One part failing leaves its tile at "?", the others are shown
                LmTools.error(e)
                if isinstance(e, FreeboxError) and e.code == "unreachable":
                    break       # Each further read would wait for its own timeout
        return data

    def show_data(self, data):
        self._loading = False
        for key in ("internet", "fibre", "calls", "wifi"):
            self.tiles[key].setText("?")
        if "internet" in data:
            connection, fibre = data["internet"]
            self.connection, self.fibre = connection, fibre
            self.show_internet()
            self.show_fibre()
        if "calls" in data:
            self.tiles["calls"].setText(str(len(data["calls"])))
        self.wifi = data.get("wifi", [])
        self.show_wifi()
        self.show_icons()
        chart.draw(self.chart, monitor.series("net", data.get("history", [])), bytes_rate=True, filled=True)
        self.fill(self.versions, [[name, name, version] for name, version in data.get("versions", [])])

    def restyle(self):
        """Colors are written in the texts and pictures: redone on a theme change."""
        self.show_internet()
        self.show_fibre()
        self.show_wifi()
        self.show_icons()

    def show_icons(self):
        states = {"internet": self.connection and self.connection.get("state") == "up",
                  "fibre": self.fibre.get("sfp_has_signal") if "sfp_pwr_rx" in self.fibre else None}
        for key, (icon, color) in TILE_ICONS.items():
            if not color:
                color = "muted" if states[key] in (None, {}) else "ok" if states[key] else "error"
            self.icons[key].setPixmap(LmTheme.svg_pixmap(icon, color, 18))

    def show_internet(self):
        if not self.connection:
            return
        up = self.connection.get("state") == "up"
        color = LmTheme.color("ok" if up else "error").name()
        lines = (f'<span style="color:{color}">{lx("Up" if up else "Down")}</span>',
                 self.connection.get("ipv4"), self.connection.get("ipv6"))
        self.tiles["internet"].setText("<br>".join(filter(None, lines)))

    def show_fibre(self):
        if "sfp_pwr_rx" not in self.fibre:
            return
        ok = self.fibre.get("sfp_has_signal")
        color = LmTheme.color("ok" if ok else "error").name()
        signal = f'<div align="center"><span style="color:{color}">{lx("Signal OK" if ok else "Bad signal")}</span></div>'
        # A table across the tile: Rx and Tx against the left edge, the values against the right one
        rows = "".join(f'<tr><td>{way}&nbsp;</td><td align="right">{self.fibre[key] / 100:.2f} dBm</td></tr>'
                       for way, key in (("Rx", "sfp_pwr_rx"), ("Tx", "sfp_pwr_tx")) if key in self.fibre)
        self.tiles["fibre"].setText(f'{signal}<table width="100%" cellspacing="0" cellpadding="0">{rows}</table>')

    def show_wifi(self):
        """Two networks a line, their icon green when active, red when not."""
        while self.wifi_grid.count():
            old = self.wifi_grid.takeAt(0).widget()
            old.setParent(None)
        self.tiles["wifi"].setVisible(not self.wifi)       # "?" while the box has said nothing
        for index, (name, active) in enumerate(self.wifi):
            png = QtCore.QByteArray()
            buffer = QtCore.QBuffer(png)
            buffer.open(QtCore.QIODevice.OpenModeFlag.WriteOnly)
            icon = "users" if name == "Guest" else "wifi"
            LmTheme.svg_pixmap(icon, "ok" if active else "error", 16).save(buffer, "PNG")
            label = QtWidgets.QLabel(f'<img width="16" height="16" src="data:image/png;base64,'
                                     f'{bytes(png.toBase64()).decode()}">&nbsp;&nbsp;{lx(name)}')
            label.setToolTip(lx("Link active" if active else "Link inactive"))
            self.wifi_grid.addWidget(label, *divmod(index, 2))

    def update_devices(self):
        devices = self.window_.devices
        new = monitor.new_devices(devices, time.time())
        self.tiles["devices"].setText(f"{sum(d.active for d in devices)} / {len(devices)}")
        self.tiles["new"].setText(str(len(new)))
        self.fill(self.new, [[d.id, d.name or d.mac, LmTools.fmt_time(d.first_seen)] for d in new])
        self.fill(self.top, [[d.id, d.name or d.mac, LmTools.fmt_bytes(d.rx_rate, "/s"),
                              LmTools.fmt_bytes(d.tx_rate, "/s")] for d in monitor.top_active(devices)])
        self.fill(self.events, [[e.device_id, time.strftime("%H:%M:%S", time.localtime(e.time)), e.name, lx(e.kind)]
                                for e in list(self.window_.events)[:20]])
