"""Device information tab, including the actions on a device."""
from PyQt6 import QtWidgets

from freeboxmonitor.api import devices as api
from freeboxmonitor.app import LmConfig, LmTools
from freeboxmonitor.app.LmTableWidget import LmTableWidget
from freeboxmonitor.app.lang import lx, mx
from freeboxmonitor.dlg.device import NameDialog, TypeDialog
from freeboxmonitor.tabs.common import item, name_item, selected_id, sync_rows

TAB_NAME = "deviceInfoTab"


def yes_no(value):
    return lx("Yes") if value else lx("No")


class DeviceInfoTab:
    def create_device_info_tab(self):
        tab = self.info_tab = QtWidgets.QWidget(objectName=TAB_NAME)
        devices = self.info_devices = LmTableWidget(objectName="infoDList")
        devices.set_columns({0: ["Key", 0, None], 1: [lx("Name"), 200, None], 2: [lx("MAC"), 140, None]})
        devices.set_header_resize([2])
        devices.set_standard_setup(self)
        devices.setMinimumWidth(360)
        devices.setMaximumWidth(460)
        devices.itemSelectionChanged.connect(self.show_device)

        attributes = self.info_attributes = LmTableWidget(objectName="infoAList")
        attributes.set_columns({0: [lx("Attribute"), 220, None], 1: [lx("Value"), 500, None]})
        attributes.set_header_resize([1])
        attributes.set_standard_setup(self, allow_sel=False, allow_sort=False)

        lists = QtWidgets.QHBoxLayout()
        lists.addWidget(devices)
        lists.addWidget(attributes, 1)

        buttons = QtWidgets.QHBoxLayout()
        buttons.setSpacing(30)
        self.device_buttons = {}
        for label, name, action in (("Refresh", "refresh", self.reread_device),
                                    ("Assign Name...", "assignName", self.assign_name_click),
                                    ("Assign Type...", "assignType", self.assign_type_click),
                                    ("Forget...", "forget", self.forget_click),
                                    ("WakeOnLAN", "wol", self.wake_click),
                                    ("Block", "block", self.block_click)):
            button = self.device_buttons[name] = QtWidgets.QPushButton(lx(label), objectName=name)
            button.clicked.connect(lambda _, a=action: a())
            buttons.addWidget(button)
        self.block_button = self.device_buttons["block"]
        self.blocked = False
        self._shown = 0         # Drops the answers meant for an earlier display

        box = QtWidgets.QVBoxLayout(tab)
        box.addLayout(lists, 1)
        box.addLayout(buttons)
        LmConfig.set_tooltips(tab, "dinfo")
        self.tabs.addTab(tab, lx("Device Infos"))
        self.update_info_buttons()

    def update_info_list(self):
        def fill(table, row, d):
            table.setItem(row, 1, name_item(self.names.get(d.mac)))
            table.setItem(row, 2, item(d.mac))
        sync_rows(self.info_devices, self.devices, fill)

    def current_device(self):
        device_id = selected_id(self.info_devices)
        return next((d for d in self.devices if d.id == device_id), None)

    def update_info_buttons(self):
        d = self.current_device()
        for name, button in self.device_buttons.items():
            button.setEnabled(d is not None)
        allowed = bool(self.session.permissions.get("parental"))
        self.block_button.setEnabled(d is not None and bool(d.mac) and allowed)
        self.block_button.setText(lx("Unblock") if self.blocked else lx("Block"))
        self.block_button.setToolTip("" if allowed else
                                     lx("Grant 'Parental control' to the FbxStat application in Freebox OS."))

    def reread_device(self):
        self.refresh(then=self.show_device)

    def show_device(self):
        d = self.current_device()
        self._shown += 1
        self.blocked = False
        self.info_attributes.setRowCount(0)
        if d is None:
            self.update_info_buttons()
            return
        self.show_attributes(d)
        self.update_info_buttons()
        if d.mac and self.session.permissions.get("parental"):
            def blocked_known(blocked, shown=self._shown):
                if shown == self._shown:
                    self.blocked = blocked
                    self.add_attribute("Blocked", yes_no(blocked))
                    self.update_info_buttons()
            self.tasks.run(lambda: api.is_blocked(self.session, d.mac), blocked_known,
                           lambda e: self.show_status(str(e)))

    def add_attribute(self, label, value):
        if value in ("", None):
            return
        row = self.info_attributes.rowCount()
        self.info_attributes.insertRow(row)
        self.info_attributes.setItem(row, 0, item(lx(label)))
        self.info_attributes.setItem(row, 1, item(str(value)))

    def show_attributes(self, d):
        for label, value in (("Local Name", self.names.get(d.mac)), ("Freebox Name", d.name), ("MAC", d.mac),
                             ("Type", lx(d.type)), ("Manufacturer", d.vendor), ("Active", yes_no(d.active)),
                             ("Reachable", yes_no(d.reachable)), ("First connection", LmTools.fmt_time(d.first_seen)),
                             ("Last seen", LmTools.fmt_time(d.last_seen)), ("Link", d.link),
                             ("Signal", None if d.signal is None else f"{d.signal} dBm"),
                             ("Received", LmTools.fmt_bytes(d.rx)), ("Sent", LmTools.fmt_bytes(d.tx)),
                             ("DNS Name", d.domain)):
            self.add_attribute(label, value)
        for label, addresses in (("IPv4 Address", d.ipv4_list), ("IPv6 Address", d.ipv6_list)):
            for address, active, reachable in addresses:
                states = [lx(s) for s, on in (("active", active), ("reachable", reachable),
                                              ("static lease", d.reserved and address == d.ipv4)) if on]
                self.add_attribute(label, f"{address} ({', '.join(states)})" if states else address)
        for name, source in d.names:
            self.add_attribute("Known as", f"{name} ({source})")
        for label, value in d.details:
            self.add_attribute(label, value)

    def write(self, work, done=None, failed=None):
        """Send a change to the box, then read it back: the screen only shows what the box says."""
        def succeeded(_):
            if done:
                done()
            self.refresh(then=self.show_device)
        self.tasks.run(work, succeeded, failed or self.show_error)

    def assign_name_click(self):
        d = self.current_device()
        dialog = NameDialog(self.names.get(d.mac), d.name, self)
        if not dialog.exec():
            return
        local, box_name = dialog.result_names()
        if local is not None:
            self.store_names([(d.mac, local)])
        if box_name:
            self.write(lambda: api.set_name(self.session, d.id, box_name))

    def assign_type_click(self):
        d = self.current_device()
        dialog = TypeDialog(d.type, self)
        if dialog.exec():
            host_type = dialog.host_type()
            self.write(lambda: api.set_type(self.session, d.id, host_type))

    def forget_click(self):
        d = self.current_device()
        if not self.ask(mx("Forget device [{}]?").format(d.name or d.mac)):
            return

        def refused(e):
            if getattr(e, "code", "") != "unreachable":
                self.device_buttons["forget"].hide()    # The box does not support it
            self.show_error(e)
        self.write(lambda: api.forget(self.session, d.id), failed=refused)

    def wake_click(self):
        d = self.current_device()
        self.write(lambda: api.wake(self.session, d.mac),
                   lambda: self.show_status(mx("Wake on LAN signal sent to [{}].").format(d.name or d.mac)))

    def block_click(self):
        d = self.current_device()
        block = not self.blocked
        question = "Block device [{}]?" if block else "Unblock device [{}]?"
        if not self.ask(mx(question).format(d.name or d.mac)):
            return

        def work():
            api.set_blocked(self.session, d.mac, block)
            if not block and api.is_blocked(self.session, d.mac):
                return mx("Device [{}] is still blocked by its access schedule.").format(d.name or d.mac)
        self.tasks.run(work, lambda warning: (warning and self.show_status(warning), self.show_device()),
                       self.show_error)
