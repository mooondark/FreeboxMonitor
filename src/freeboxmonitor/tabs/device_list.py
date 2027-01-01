"""Device list tab."""
import ipaddress
from enum import IntEnum

from PyQt6 import QtCore, QtGui, QtWidgets

from freeboxmonitor.app import LmConfig, LmQtTools, LmTools
from freeboxmonitor.app.LmIcons import LmIcon
from freeboxmonitor.app.LmTheme import LmTheme
from freeboxmonitor.app.LmTableWidget import LmTableWidget, CenteredIconsDelegate
from freeboxmonitor.app.lang import lx
from freeboxmonitor.tabs.common import item, sync_rows

TAB_NAME = "deviceListTab"

# Freebox host types shown with the LiveboxMonitor device icons
TYPE_ICONS = {
    "workstation": "Desktop", "laptop": "Laptop", "smartphone": "Mobile", "tablet": "Tablet", "printer": "Printer",
    "vg_console": "Game Console", "television": "TV", "nas": "Nas", "ip_camera": "IP Camera", "ip_phone": "Phone",
    "freebox_player": "Set-top Box", "freebox_hd": "Set-top Box", "freebox_wifi": "Acces Point",
    "networking_device": "Switch4", "multimedia_device": "HiFi", "thermostat": "Power Meter",
    "outlet": "Smart Plug", "light": "Color Bulb", "appliances": "AC Outlet",
}


class Col(IntEnum):
    Key = 0
    Type = 1
    Name = 2
    MAC = 3
    IP = 4
    IPv6 = 5
    Link = 6
    Vendor = 7
    Active = 8
    Wifi = 9
    Rx = 10
    Tx = 11
    RxRate = 12
    TxRate = 13


# Columns sized on their longest value, with the most characters some may take
FITTED = {Col.Name: None, Col.MAC: None, Col.IP: None, Col.IPv6: None, Col.Link: None, Col.Vendor: 32}


def wifi_level(signal):
    return sum(signal >= limit for limit in (-90, -80, -70, -60, -50))


def icon_item(pixmap, sort_value, export):
    cell = item("", sort_value)
    if pixmap is not None:
        cell.setIcon(QtGui.QIcon(pixmap))
    cell.setData(LmQtTools.ItemDataRole.ExportRole, export)
    return cell


class DeviceListTab:
    def create_device_list_tab(self):
        tab = QtWidgets.QWidget(objectName=TAB_NAME)
        table = self.device_list = LmTableWidget(objectName="deviceList")
        table.set_columns({Col.Key: ["Key", 0, None], Col.Type: [lx("T"), 48, None],
                           Col.Name: [lx("Name"), 200, None],
                           Col.MAC: [lx("MAC"), 130, None], Col.IP: [lx("IP"), 115, None], Col.IPv6: [lx("Local IPv6"), 195, None],
                           Col.Link: [lx("Link"), 140, None], Col.Vendor: [lx("Manufacturer"), 180, None],
                           Col.Active: [lx("A"), 34, None],
                           Col.Wifi: [lx("Wifi"), 55, None], Col.Rx: [lx("Rx"), 70, None], Col.Tx: [lx("Tx"), 70, None],
                           Col.RxRate: [lx("RxRate"), 75, None], Col.TxRate: [lx("TxRate"), 75, None]})
        table.set_header_resize([])    # Every column can be resized by hand
        table.setWordWrap(False)       # A cut text fills its column instead of stopping at a whole word
        self._fitted = {}     # Longest value each fitted column was sized on
        table.set_standard_setup(self)
        table.setItemDelegate(CenteredIconsDelegate(self, [Col.Type, Col.Active, Col.Wifi], Col.Active))
        table.sortItems(Col.Active, QtCore.Qt.SortOrder.DescendingOrder)
        table.doubleClicked.connect(self.open_device_info)

        buttons = QtWidgets.QHBoxLayout()
        buttons.setSpacing(30)
        for label, name, action in (("Refresh", "refresh", self.refresh),
                                    ("Device Infos", "deviceInfo", self.open_device_info),
                                    ("IPv6...", "ipv6", self.show_ipv6), ("DNS...", "dns", self.show_dns)):
            button = QtWidgets.QPushButton(lx(label), objectName=name)
            button.clicked.connect(lambda _, a=action: a())
            buttons.addWidget(button)

        box = QtWidgets.QVBoxLayout(tab)
        box.addWidget(table, 1)
        box.addLayout(buttons)
        LmConfig.set_tooltips(tab, "dlist")
        self.tabs.addTab(tab, lx("Device List"))

    def fill_device_row(self, table, row, d):
        type_key = TYPE_ICONS.get(d.type, "Unknown")
        cells = {
            Col.Type: icon_item(LmTheme.device_pixmap(type_key), d.type, lx(d.type)),
            Col.Name: item(d.name),
            Col.MAC: item(d.mac),
            Col.IPv6: item(d.ipv6_local),
            Col.Link: item(d.link),
            Col.Vendor: item(d.vendor),
            Col.Active: icon_item(LmIcon.ActivePixmap if d.active else LmIcon.InactivePixmap, int(d.active), d.active),
        }
        ip = cells[Col.IP] = item(d.ipv4, int(ipaddress.ip_address(d.ipv4)) if d.ipv4 else 0)
        if d.ipv4 and not d.ipv4_reachable:
            ip.setForeground(LmTheme.color("error"))
            ip.setData(LmQtTools.ItemDataRole.UnreachableRole, True)
            ip.setToolTip(lx("Unreachable"))
        if d.reserved:
            ip.setFont(LmQtTools.BOLD_FONT)
        if d.wifi and d.signal is not None:
            level = wifi_level(d.signal)
            cells[Col.Wifi] = icon_item(getattr(LmIcon, f"WifiSignal{level}Pixmap"), level, f"{d.signal} dBm")
        else:
            cells[Col.Wifi] = item("", -1)
        for col, value, suffix in ((Col.Rx, d.rx, ""), (Col.Tx, d.tx, ""),
                                   (Col.RxRate, d.rx_rate, "/s"), (Col.TxRate, d.tx_rate, "/s")):
            cells[col] = item(LmTools.fmt_bytes(value, suffix), -1 if value is None else value)
        cells[Col.Vendor].setToolTip(d.vendor)      # Readable when the column cuts it
        for col, cell in cells.items():
            table.setItem(row, col, cell)

    def update_device_list(self):
        sync_rows(self.device_list, self.devices, self.fill_device_row)
        for column, limit in FITTED.items():
            self.fit_column(column, limit)

    def fit_column(self, column, limit):
        table = self.device_list
        texts = [table.item(row, column).text() for row in range(table.rowCount())]
        longest = max(texts, key=len, default="")
        if longest == self._fitted.get(column):
            return      # Only when it changes, so that a width chosen by hand survives the automatic refresh
        self._fitted[column] = longest
        table.resizeColumnToContents(column)
        if limit and len(longest) > limit:
            metrics = table.fontMetrics()
            padding = table.columnWidth(column) - metrics.horizontalAdvance(longest)
            table.setColumnWidth(column, metrics.horizontalAdvance(longest[:limit]) + padding)
