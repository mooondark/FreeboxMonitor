"""Dashboard tab: the network at a glance."""
import datetime
import time

from PyQt6 import QtCore, QtWidgets

from freeboxmonitor.api import box, monitor
from freeboxmonitor.api.session import FreeboxError
from freeboxmonitor.app import LmTools
from freeboxmonitor.app.lang import lx
from freeboxmonitor.tabs import chart
from freeboxmonitor.tabs.common import selected_id
from freeboxmonitor.tabs.settings import SettingsTab

TAB_NAME = "dashboardTab"
RELOAD_MS = 60_000


class DashboardTab(SettingsTab):
    def __init__(self, window):
        super().__init__(window, TAB_NAME)
        self._loading = False
        layout = QtWidgets.QVBoxLayout(self)

        tiles = QtWidgets.QHBoxLayout()
        self.tiles = {}
        for key, title in (("internet", "Internet"), ("fibre", "Fibre"), ("devices", "Active devices"),
                           ("new", "New devices (7 days)"), ("calls", "Missed calls today"), ("wifi", "Wi-Fi")):
            group = QtWidgets.QGroupBox(lx(title))
            label = self.tiles[key] = QtWidgets.QLabel("?", wordWrap=True)
            font = label.font()
            font.setPointSizeF(font.pointSizeF() * 1.25)
            label.setFont(font)
            QtWidgets.QVBoxLayout(group).addWidget(label)
            tiles.addWidget(group, 1)
        layout.addLayout(tiles)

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
            tables.addWidget(QtWidgets.QLabel(lx(title)), 0, column)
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
                 "calls": lambda: monitor.missed_calls(session, midnight), "wifi": lambda: box.wifi_enabled(session),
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
            up = connection.get("state") == "up"
            self.tiles["internet"].setText(f"{lx('Up') if up else lx('Down')}\n{connection.get('ipv4', '')}")
            if "sfp_pwr_rx" in fibre:
                signal = lx("Signal OK") if fibre.get("sfp_has_signal") else lx("No signal")
                self.tiles["fibre"].setText(f"{signal}\nRx {fibre['sfp_pwr_rx'] / 100:.2f} dBm")
        if "calls" in data:
            self.tiles["calls"].setText(str(len(data["calls"])))
        if "wifi" in data:
            self.tiles["wifi"].setText(lx("Enabled") if data["wifi"] else lx("Disabled"))
        chart.draw(self.chart, monitor.series("net", data.get("history", [])), bytes_rate=True)
        self.fill(self.versions, [[name, name, version] for name, version in data.get("versions", [])])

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
