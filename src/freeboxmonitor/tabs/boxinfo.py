"""Freebox information tab."""
from PyQt6 import QtWidgets

from freeboxmonitor.app import LmTools
from freeboxmonitor.app.lang import lx
from freeboxmonitor.api import monitor
from freeboxmonitor.tabs.settings import SettingsTab

TAB_NAME = "boxInfoTab"


class BoxInfoTab(SettingsTab):
    def __init__(self, window):
        super().__init__(window, TAB_NAME)
        self.table = self.make_table([("Attribute", 300), ("Value", 500)], sortable=False)
        box = QtWidgets.QVBoxLayout(self)
        box.addWidget(self.table, 1)
        box.addLayout(self.button_bar((("Refresh", "refresh", self.load),)))
        self.decorate()

    def read(self):
        session = self.window_.session
        return session.get("system/"), monitor.internet(session), session.get("lan/config/")

    @staticmethod
    def rows(data):
        """(label, value) of what `read` gave; also shown on the map."""
        system, (connection, fibre), lan = data
        dbm = lambda v: "" if v is None else f"{v / 100:.2f} dBm"
        rows = [
            ("Model", system.get("model_info", {}).get("pretty_name")), ("Firmware", system.get("firmware_version")),
            ("Serial number", system.get("serial")), ("MAC", system.get("mac")), ("Uptime", system.get("uptime")),
            *((s.get("name"), f"{s.get('value')} °C") for s in system.get("sensors", [])),
            *((f.get("name"), f"{f.get('value')} rpm") for f in system.get("fans", [])),
            ("Internet", connection.get("state")), ("Line type", connection.get("media")),
            ("IPv4 Address", connection.get("ipv4")), ("IPv6 Address", connection.get("ipv6")),
            ("Maximum download", LmTools.fmt_bytes((connection.get("bandwidth_down") or 0) / 8, "/s")),
            ("Maximum upload", LmTools.fmt_bytes((connection.get("bandwidth_up") or 0) / 8, "/s")),
            ("Received", LmTools.fmt_bytes(connection.get("bytes_down"))),
            ("Sent", LmTools.fmt_bytes(connection.get("bytes_up"))),
            ("Optical module", " ".join(filter(None, (fibre.get("sfp_vendor"), fibre.get("sfp_model"))))),
            ("Optical power received", dbm(fibre.get("sfp_pwr_rx"))),
            ("Optical power sent", dbm(fibre.get("sfp_pwr_tx"))),
            ("Local network name", lan.get("name")), ("Box address", lan.get("ip")), ("Mode", lan.get("mode")),
        ]
        return [(str(label), str(value)) for label, value in rows if value]

    def show_data(self, data):
        self.fill(self.table, [[label, lx(label), value] for label, value in self.rows(data)])
