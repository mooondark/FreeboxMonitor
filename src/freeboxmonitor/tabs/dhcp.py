"""DHCP tab."""
import ipaddress

from PyQt6 import QtWidgets

from freeboxmonitor.api import dhcp as api
from freeboxmonitor.app.lang import lx, mx
from freeboxmonitor.tabs.common import item, selected_id
from freeboxmonitor.tabs.settings import SettingsTab

TAB_NAME = "dhcpTab"
WARNING = "Changing these settings may cut your connection."


def ip_item(ip):
    try:
        return item(ip, int(ipaddress.IPv4Address(ip)))
    except ValueError:
        return item(ip, 0)


def duration(seconds):
    return f"{seconds // 3600} h {seconds % 3600 // 60:02d} min"


class DhcpTab(SettingsTab):
    def __init__(self, window):
        super().__init__(window, TAB_NAME)
        self.config, self.leases = None, []
        self.static = self.make_table([("Name", 160), ("MAC", 130), ("IP", 105), ("Comment", 120)])
        self.dynamic = self.make_table([("Name", 140), ("MAC", 130), ("IP", 105), ("Time left", 105), ("Static", 60)])
        self.server = self.make_table([("Attribute", 200), ("Value", 250)], sortable=False)

        grid = QtWidgets.QGridLayout(self)
        for column, (title, table) in enumerate((("Static leases", self.static), ("Current leases", self.dynamic))):
            grid.addWidget(QtWidgets.QLabel(lx(title)), 0, column)
            grid.addWidget(table, 1, column)
        grid.addWidget(QtWidgets.QLabel(lx("DHCP server")), 2, 0)
        grid.addWidget(self.server, 3, 0, 1, 2)
        grid.setRowStretch(1, 3)
        grid.setRowStretch(3, 2)
        grid.addLayout(self.button_bar((("Refresh", "refresh", self.load), ("Add...", "addBinding", self.add_click),
                                        ("Edit...", "editBinding", self.edit_click),
                                        ("Delete", "delBinding", self.delete_click),
                                        ("DHCP Setup...", "dhcpSetup", self.setup_click))), 4, 0, 1, 2)
        self.decorate()

    def read(self):
        return api.read(self.window_.session)

    def device_name(self, mac, fallback):
        return next((d.name for d in self.window_.devices if d.mac == mac), fallback)

    def show_data(self, data):
        self.config, self.leases, current = data
        self.fill(self.static, [[s.id, self.device_name(s.mac, s.hostname), s.mac, ip_item(s.ip), s.comment]
                                for s in self.leases])
        self.fill(self.dynamic, [[d.mac, self.device_name(d.mac, d.hostname), d.mac, ip_item(d.ip),
                                  item(duration(d.remaining), d.remaining), lx("Yes") if d.static else lx("No")]
                                 for d in current])
        c = self.config
        rows = [("DHCP enabled", lx("Yes") if c.enabled else lx("No")), ("Range start", c.start),
                ("Range end", c.end), ("Gateway", c.gateway), ("Netmask", c.netmask), ("DNS servers", ", ".join(c.dns)),
                ("Custom IPv6 DNS", lx("Yes") if c.dns6_custom else lx("No")),
                ("IPv6 DNS servers", ", ".join(filter(None, c.dns6)))]
        self.fill(self.server, [[label, lx(label), value] for label, value in rows])

    def selected_lease(self):
        lease_id = selected_id(self.static)
        return next((s for s in self.leases if s.id == lease_id), None)

    def add_click(self):
        if self.config is None:
            return
        # Starts from the selected current lease, to turn it into a static one
        rows = self.dynamic.selectionModel().selectedRows()
        mac = self.dynamic.item(rows[0].row(), 2).text() if rows else ""
        ip = self.dynamic.item(rows[0].row(), 3).text() if rows else ""
        values = self.form("Add a static lease", [("MAC", mac), ("IP", ip), ("Comment", "")],
                           lambda v: api.validate_lease(v[0], v[1], self.config, self.leases))
        if values:
            self.write(lambda: api.add_lease(self.window_.session, *values))

    def edit_click(self):
        lease = self.selected_lease()
        if lease is None:
            return
        values = self.form("Edit a static lease", [("IP", lease.ip), ("Comment", lease.comment)],
                           lambda v: api.validate_lease(lease.mac, v[0], self.config, self.leases, lease.id))
        if values:
            self.write(lambda: api.update_lease(self.window_.session, lease.id, *values))

    def delete_click(self):
        lease = self.selected_lease()
        if lease and self.window_.ask(mx("Delete the static lease {}?").format(f"{lease.mac} → {lease.ip}")):
            self.write(lambda: api.delete_lease(self.window_.session, lease.id))

    def setup_click(self):
        c = self.config
        if c is None:
            return

        def build(v):
            return api.DhcpConfig(v[0], v[1], v[2], c.gateway, c.netmask, [s for s in v[3:8] if s], v[8], v[9:11])
        values = self.form("DHCP Setup...", [("DHCP enabled", c.enabled), ("Range start", c.start),
                                             ("Range end", c.end),
                                             *((mx("DNS server {}").format(i + 1), (c.dns[i:i + 1] or [""])[0])
                                               for i in range(api.DNS_SLOTS)),
                                             ("Force custom IPv6 DNS servers", c.dns6_custom),
                                             ("Primary IPv6 DNS server", c.dns6[0]),
                                             ("Secondary IPv6 DNS server", c.dns6[1])],
                           lambda v: api.validate_config(build(v)), WARNING)
        if values and self.window_.ask(mx(WARNING + " Continue?")):
            new = build(values)

            def work():
                api.save_config(self.window_.session, new)
                if (new.dns6_custom, new.dns6) != (c.dns6_custom, c.dns6):
                    api.save_ipv6_dns(self.window_.session, new.dns6_custom, new.dns6)
            self.write(work)
