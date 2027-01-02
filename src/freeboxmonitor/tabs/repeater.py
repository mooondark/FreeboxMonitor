"""Repeater tab: their state and the devices behind the selected one."""
from PyQt6 import QtWidgets

from freeboxmonitor.api.devices import split_link
from freeboxmonitor.app.lang import lx
from freeboxmonitor.tabs.common import selected_id
from freeboxmonitor.tabs.settings import SettingsTab

TAB_NAME = "repeaterTab"


def address(value):
    """The box sends an object, empty while the repeater is off; its content is not documented."""
    if isinstance(value, dict):
        return ", ".join(v for v in value.values() if isinstance(v, str))
    return str(value or "")


class RepeaterTab(SettingsTab):
    def __init__(self, window):
        super().__init__(window, TAB_NAME)
        self.repeaters = []
        self.table = self.make_table([("Name", 200), ("Connection", 130), ("Model", 130), ("Firmware", 100),
                                      ("IPv4 Address", 150), ("Serial number", 200)])
        self.devices = self.make_table([("Name", 260), ("Link", 200), ("IPv4 Address", 150), ("MAC", 160)])
        self.table.itemSelectionChanged.connect(self.update_devices)
        self.devices.doubleClicked.connect(lambda _: window.show_device_info(selected_id(self.devices)))
        box = QtWidgets.QVBoxLayout(self)
        box.addWidget(self.table, 1)
        box.addWidget(QtWidgets.QLabel(lx("Connected devices")))
        box.addWidget(self.devices, 2)
        box.addLayout(self.button_bar((("Refresh", "refresh", self.load),)))
        self.decorate()

    def read(self):
        return self.window_.session.get("repeater/") or []

    def show_data(self, repeaters):
        self.repeaters = repeaters
        self.fill(self.table, [[str(r.get("id", "")), r.get("name") or "", lx(r.get("connection") or ""),
                                r.get("model") or "", r.get("firmware_version") or "", address(r.get("ip")), r.get("sn") or ""]
                               for r in repeaters])
        if repeaters and not selected_id(self.table):
            self.table.selectRow(0)
        self.update_devices()

    def update_devices(self):
        chosen = selected_id(self.table)
        name = next((r.get("name") for r in self.repeaters if str(r.get("id", "")) == chosen), None)
        self.fill(self.devices, [[d.id, d.name or d.mac, d.link, d.ipv4, d.mac] for d in self.window_.devices
                                 if d.active and name and split_link(d.link)[0] == name])
