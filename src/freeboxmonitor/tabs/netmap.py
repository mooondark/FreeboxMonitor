"""Map tab: which device hangs where."""
from PyQt6 import QtCore, QtWidgets

from freeboxmonitor.api import monitor
from freeboxmonitor.app.lang import lx

TAB_NAME = "mapTab"


class MapTab(QtWidgets.QWidget):
    def __init__(self, window):
        super().__init__(objectName=TAB_NAME)
        self.window_ = window
        self._shown = None
        self.tree = QtWidgets.QTreeWidget()
        self.tree.setHeaderLabels([lx("Name"), lx("IPv4 Address"), lx("MAC")])
        self.tree.setColumnWidth(0, 420)
        self.tree.setColumnWidth(1, 160)
        self.tree.itemDoubleClicked.connect(lambda node, _: self.open_item(node))
        box = QtWidgets.QVBoxLayout(self)
        box.addWidget(self.tree)

    def show_devices(self, devices):
        tree = monitor.topology(devices)
        shown = [(ap, link, [(d.id, d.name or d.mac, d.ipv4, d.mac) for d in members])
                 for ap, links in tree.items() for link, members in links.items()]
        if shown == self._shown:
            return      # Rebuilding would lose the selection and the scroll position
        self._shown = shown
        collapsed = {node.data(0, QtCore.Qt.ItemDataRole.UserRole) for node in self._branches() if not node.isExpanded()}
        scroll = self.tree.verticalScrollBar().value()
        current = self.tree.currentItem()
        selected = current.data(0, QtCore.Qt.ItemDataRole.UserRole + 1) if current else None
        self.tree.clear()
        access_points = {}
        for ap, link, members in shown:
            if ap not in access_points:
                access_points[ap] = self._branch(self.tree, "Freebox" if ap == "Box" else ap, ap)
            branch = self._branch(access_points[ap], f"{lx(link)} ({len(members)})", f"{ap}/{link}")
            for device_id, name, ip, mac in members:
                leaf = QtWidgets.QTreeWidgetItem(branch, [name, ip, mac])
                leaf.setData(0, QtCore.Qt.ItemDataRole.UserRole + 1, device_id)
                if device_id == selected:
                    self.tree.setCurrentItem(leaf)
        for node in self._branches():
            node.setExpanded(node.data(0, QtCore.Qt.ItemDataRole.UserRole) not in collapsed)
        self.tree.verticalScrollBar().setValue(scroll)

    @staticmethod
    def _branch(parent, text, key):
        node = QtWidgets.QTreeWidgetItem(parent, [text])
        node.setData(0, QtCore.Qt.ItemDataRole.UserRole, key)
        return node

    def _branches(self):
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            yield top
            yield from (top.child(j) for j in range(top.childCount()))

    def open_item(self, node):
        device_id = node.data(0, QtCore.Qt.ItemDataRole.UserRole + 1)
        if device_id:
            self.window_.show_device_info(device_id)
