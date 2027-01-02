"""Map tab: which active device hangs where. The box says nothing of where an inactive one was."""
from PyQt6 import QtCore, QtWidgets

from freeboxmonitor.api import devices as api
from freeboxmonitor.app import LmConfig, LmTools
from freeboxmonitor.app.LmConfig import LmConf
from freeboxmonitor.app.lang import lx
from freeboxmonitor.tabs import mapview as mv
from freeboxmonitor.tabs.device_list import TYPE_ICONS, wifi_level

TAB_NAME = "mapTab"


def build_tree(devices, ports=()):
    """Box, then ports and Wi-Fi bands, then devices. Repeaters carry their own devices."""
    root = mv.MapNode("#BOX#", mv.KIND_BOX, "Freebox", link=mv.LINK_BOX, icon="router")
    shown = [d for d in devices if d.active]
    used = {d.link.partition(" · ")[0] for d in shown}
    hosts = {d.repeater: d for d in devices if d.repeater}
    # A repeater with devices behind it is shown even when the box lists it as inactive
    shown += [d for name, d in hosts.items() if name in used and not d.active]
    shown.sort(key=lambda d: (d.link, (d.name or d.mac).lower()))

    access_points = {"Box": root}
    nodes = []
    for d in shown:
        node = mv.MapNode(d.id, mv.KIND_DEVICE, d.name or d.mac, d.ipv4, icon=TYPE_ICONS.get(d.type, "Unknown"))
        node._device_key = d.id
        node._tooltip = "\n".join(t for t in (node._name, d.vendor, d.mac, d.ipv4) if t)
        if d.signal is not None:
            node._rating = wifi_level(d.signal)
        if d.repeater and (d.active or d.repeater in used):
            node._kind, node._icon, node._name = mv.KIND_REPEATER, "Acces Point", d.repeater
            access_points[d.repeater] = node
        nodes.append((d, node))
    for name in sorted(used - set(access_points) - {""}):
        if not name.startswith("Port "):        # A repeater missing from the device list
            access_points[name] = mv.MapNode(f"#AP#{name}", mv.KIND_REPEATER, name, icon="Acces Point")

    # Two passes: the box's groups must come first, Wi-Fi on the left and Ethernet on the right
    interfaces = {}
    for d, node in nodes:
        where, _, link = d.link.partition(" · ")
        if where.startswith("Port "):
            where, link = "Box", where
        parent = access_points.get(where, root)
        if parent is node:
            parent = root
        node._parent_key = (parent, link)
        if link:
            interfaces[(parent._id, link)] = (parent, link)

    created, groups = {}, {}
    for wifi, group_id, title, color, icon in ((True, "#WIFI#", "Wifi", mv.LINK_WIFI, "wifi"),
                                                (False, "#ETHERNET#", lx("Ethernet"), mv.LINK_BOX, "network")):
        for key, (parent, link) in sorted(interfaces.items()):
            if link.startswith("Wi-Fi") != wifi:
                continue
            band = link.replace("Wi-Fi", "").strip(" G")
            name = f"{band} GHz" if wifi and band else link
            interface = mv.MapNode(f"{parent._id}/{link}", mv.KIND_INTERFACE, name,
                                   link=mv.LINK_BANDS.get(band, mv.LINK_WIFI) if wifi else mv.LINK_BOX,
                                   icon="wifi" if wifi else "ethernet-port")   # A port is part of the box
            if parent is root:
                if wifi not in groups:
                    groups[wifi] = root.add(mv.MapNode(group_id, mv.KIND_GROUP, title, link=color, icon=icon))
                groups[wifi].add(interface)
            else:
                parent.add(interface)
            created[key] = interface

    if False in groups:
        groups[False]._tooltip = "\n".join(f"{name} : {lx('Link active' if up else 'Link inactive')}" for name, up, *_ in ports)
    details = {name: rest for name, *rest in ports}
    for interface in created.values():
        if interface._icon == "ethernet-port":
            lines = [interface._name]
            if interface._name in details:
                _, speed, received, sent = details[interface._name]
                lines += [f"{lx('Mode')} : {speed}", f"{lx('Bytes received')} : {LmTools.fmt_bytes(received)}",
                          f"{lx('Bytes sent')} : {LmTools.fmt_bytes(sent)}"]
            interface._tooltip = "\n".join(lines)

    for d, node in nodes:
        parent, link = node._parent_key
        target = created[(parent._id, link)] if link else parent
        node._link = target._link if link.startswith("Wi-Fi") else mv.LINK_ETHERNET
        target.add(node)
    for node in access_points.values():
        if node is not root and node._parent is None:
            root.add(node)

    for interface in created.values():
        if interface._icon == "ethernet-port" and len(interface._children) > 1:
            _add_switch(interface)
    return root


def _add_switch(interface):
    """The box does not say so, but several devices behind one port means there is a switch."""
    children = list(interface._children)
    switch = interface.add(mv.MapNode(f"#SWITCH#{interface._id}", mv.KIND_SWITCH, "Switch", lx("deduced"),
                                      icon="network"))
    switch._tooltip = lx("Several devices are connected to this port, so there is a network switch")
    for node in children:
        node.move_to(switch)


class MapTab(QtWidgets.QWidget):
    def __init__(self, window):
        super().__init__(objectName=TAB_NAME)
        self.window_ = window
        self.devices = []
        self.ports = []
        self._loading = False

        self.view = mv.MapView(self)
        self.view.set_offsets(dict(LmConf.MapPositions))
        self.view._device_double_clicked.connect(window.show_device_info)
        self.view._positions_changed.connect(self.save_positions)
        self.view._drag_ended.connect(self.redraw)

        legend = []
        self.marks = []
        for color, name in ((mv.LINK_ETHERNET, lx("Ethernet")), ("map_wifi2", "2.4 GHz"), ("map_wifi5", "5 GHz"),
                            ("map_wifi6", "6 GHz")):
            mark = QtWidgets.QLabel()
            mark.setFixedSize(16, 3)
            self.marks.append((mark, color))
            text = QtWidgets.QLabel(name)
            text.ensurePolished()
            # Some displays draw a text slightly wider than measured: without a margin its last letter is cut
            text.setMinimumWidth(text.fontMetrics().horizontalAdvance(name) + 6)
            legend += [mark, text]
        self.view.add_panel(legend, QtCore.Qt.Corner.BottomLeftCorner)

        buttons = []
        for text, slot, width in (("−", lambda: self.view.zoom(1 / 1.25, True), 38),
                                  ("+", lambda: self.view.zoom(1.25, True), 38),
                                  (lx("Fit"), self.view.fit, None), (lx("Reset layout"), self.reset_click, None)):
            button = QtWidgets.QPushButton(text)
            button.clicked.connect(slot)
            if width:
                button.setFixedWidth(width)
            buttons.append(button)
        self.view.add_panel(buttons, QtCore.Qt.Corner.BottomRightCorner)

        self.counts = QtWidgets.QLabel()
        refresh = QtWidgets.QPushButton(lx("Refresh"), objectName="refresh")
        refresh.clicked.connect(lambda: window.refresh())
        header = QtWidgets.QHBoxLayout()
        header.addWidget(self.counts, 1)
        header.addWidget(refresh)
        box = QtWidgets.QVBoxLayout(self)
        box.addLayout(header)
        box.addWidget(self.view, 1)
        self.view.place_panels()
        self.restyle()

    def restyle(self):
        """What does not follow the theme by itself: legend marks and cached nodes."""
        for mark, color in self.marks:
            mark.setStyleSheet(f"background: {mv.LmTheme.Colors[color]};")
        for item in self.view.scene().items():
            item.update()
        self.view.viewport().update()

    def show_devices(self, devices):
        self.devices = devices
        self.redraw()
        if self.isVisible():
            self.load()

    def load(self):
        """Port states and counters, only needed by the tooltips: read while the map is shown."""
        if self._loading:
            return
        self._loading = True
        self.window_.tasks.run(lambda: api.ports(self.window_.session), self.show_ports, self.ports_failed)

    def show_ports(self, ports):
        self._loading = False
        self.ports = ports
        self.redraw()

    def ports_failed(self, _):
        self._loading = False       # Already logged: the map stays, without these details

    def redraw(self):
        if self.view.is_dragging():
            return      # Called again at the end of the drag
        root = build_tree(self.devices, self.ports)
        self.view.set_tree(root)
        kinds = [n._kind for n in root.walk()]
        self.counts.setText(lx("Active devices: {}   Wifi repeaters: {}   Switches: {}").format(
            sum(d.active for d in self.devices), kinds.count(mv.KIND_REPEATER), kinds.count(mv.KIND_SWITCH)))

    def save_positions(self):
        LmConf.MapPositions = dict(self.view._offsets)
        LmConf.save()

    def reset_click(self):
        LmConf.MapPositions = {}
        LmConf.save()
        self.view.reset_layout()
