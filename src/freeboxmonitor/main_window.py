"""Main window: sidebar, tabs and periodic refresh."""
import collections
import time

from PyQt6 import QtCore, QtGui, QtWidgets

from freeboxmonitor import __version__
from freeboxmonitor.api import devices as api, monitor
from freeboxmonitor.app import LmConfig
from freeboxmonitor.app.LmConfig import LmConf
from freeboxmonitor.app.LmIcons import LmIcon
from freeboxmonitor.app.LmSidebar import LmSidebar, LmPageHeader, LmTabWidget
from freeboxmonitor.app.lang import lx, mx
from freeboxmonitor.app.tasks import Tasks
from freeboxmonitor.dlg.network import TableDialog
from freeboxmonitor.tabs import chart, device_info, device_list
from freeboxmonitor.tabs.actions import ActionsTab
from freeboxmonitor.tabs.boxinfo import BoxInfoTab
from freeboxmonitor.tabs.dashboard import DashboardTab
from freeboxmonitor.tabs.events import EventsTab
from freeboxmonitor.tabs.graphs import GraphTab
from freeboxmonitor.tabs.netmap import MapTab
from freeboxmonitor.tabs.phone import PhoneTab
from freeboxmonitor.tabs.repeater import RepeaterTab
from freeboxmonitor.tabs.common import find_row, selected_id
from freeboxmonitor.tabs.dhcp import DhcpTab
from freeboxmonitor.tabs.nat import NatTab

REFRESH_MS = 3000


class CursorTask:
    """Busy cursor, as expected by the table export."""
    def start(self, message):
        QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.CursorShape.WaitCursor)

    def end(self):
        QtWidgets.QApplication.restoreOverrideCursor()


class MainWindow(QtWidgets.QMainWindow, device_list.DeviceListTab, device_info.DeviceInfoTab):
    def __init__(self, session, start=True):
        super().__init__()
        self.session = session
        self.devices = []
        self.events = collections.deque(maxlen=1000)    # Newest first
        self._previous = None
        self.tasks = Tasks(self)
        self._task = CursorTask()
        self._refreshing = False
        self._after_refresh = []
        self.setWindowTitle(f"Freebox Monitor {__version__}")
        self.setWindowIcon(QtGui.QIcon(LmIcon.AppIconPixmap))
        self.resize(1500, 800)
        self.statusBar()

        self.tabs = LmTabWidget(self, objectName="tabWidget")
        self.dashboard_tab = DashboardTab(self)
        self.tabs.addTab(self.dashboard_tab, lx("Dashboard"))
        self.create_device_list_tab()
        self.create_device_info_tab()
        self.graphs_tab, self.events_tab, self.boxinfo_tab = GraphTab(self), EventsTab(self), BoxInfoTab(self)
        self.tabs.addTab(self.graphs_tab, lx("Graph"))
        self.tabs.addTab(self.boxinfo_tab, lx("Freebox Infos"))
        self.tabs.addTab(self.events_tab, lx("Events"))
        self.map_tab, self.repeater_tab, self.phone_tab = MapTab(self), RepeaterTab(self), PhoneTab(self)
        self.tabs.addTab(self.map_tab, lx("Map"))
        self.tabs.addTab(self.repeater_tab, lx("Repeaters"))
        self.tabs.addTab(self.phone_tab, lx("Phone"))
        self.dhcp_tab, self.nat_tab = DhcpTab(self), NatTab(self)
        self.tabs.addTab(self.dhcp_tab, lx("DHCP"))
        self.tabs.addTab(self.nat_tab, lx("NAT/PAT"))
        self.actions_tab = ActionsTab(self)
        self.tabs.addTab(self.actions_tab, lx("Actions"))
        self.tabs.currentChanged.connect(self.load_tab)
        groups = [("", {self.dashboard_tab.objectName(): "layout-dashboard"}),
                  (lx("Monitoring"), {device_list.TAB_NAME: "monitor", device_info.TAB_NAME: "info",
                                      self.graphs_tab.objectName(): "chart-line",
                                      self.boxinfo_tab.objectName(): "gauge",
                                      self.events_tab.objectName(): "bell",
                                      self.phone_tab.objectName(): "phone"}),
                  (lx("Network"), {self.map_tab.objectName(): "waypoints", self.dhcp_tab.objectName(): "network",
                                   self.nat_tab.objectName(): "route"}),
                  (lx("Equipment"), {self.repeater_tab.objectName(): "radio-tower"}),
                  ("", {self.actions_tab.objectName(): "zap"})]
        self.sidebar = LmSidebar(self.tabs, groups)
        self.sidebar.theme_chosen.connect(self.set_theme)
        central = QtWidgets.QWidget(self, objectName="centralWidget")
        hbox = QtWidgets.QHBoxLayout(central)
        hbox.setContentsMargins(0, 0, 0, 0)
        hbox.setSpacing(0)
        page = QtWidgets.QVBoxLayout()
        page.addWidget(LmPageHeader(self.tabs))
        page.addWidget(self.tabs, 1)
        hbox.addWidget(self.sidebar)
        hbox.addLayout(page, 1)
        self.setCentralWidget(central)

        self._timer = QtCore.QTimer(self, singleShot=True, interval=REFRESH_MS)
        self._timer.timeout.connect(self.refresh)
        self._auto_refresh = start
        if start:
            QtCore.QTimer.singleShot(0, self.connect_box)

    def set_theme(self, dark):
        LmConf.DarkTheme = dark
        LmConf.save()
        LmConfig.apply_theme()
        self.setWindowIcon(QtGui.QIcon(LmIcon.AppIconPixmap))
        self.sidebar.refresh()
        LmConfig.repaint_buttons(self)
        self.update_device_list()       # Its icons and colors are stored in the cells
        for plot in (self.dashboard_tab.chart, self.graphs_tab.plot):
            chart.recolor(plot)
        self.map_tab.restyle()
        self.dashboard_tab.restyle()

    def load_tab(self, _):
        load = getattr(self.tabs.currentWidget(), "load", None)
        if load:
            load()

    # Connection & refresh
    def connect_box(self):
        self.show_status(lx("Loading..."))
        self.refresh()
        if self.session.has_token():
            self.load_tab(None)

    def register(self):
        def done(_):
            self._refreshing = False
            self.refresh()

        def failed(error):
            self._refreshing = False      # No automatic retry: the Refresh button asks again
            self.show_status(str(error), 0)
            self.show_error(error)
        self._refreshing = True
        self.show_status(lx("Accept the request on the Freebox screen..."), 0)
        self.tasks.run(self.session.register, done, failed)

    def refresh(self, then=None):
        """Read the devices again. `then` runs once a read started after this call is displayed."""
        if then:
            self._after_refresh.append(then)
        self._timer.stop()
        if self._refreshing:
            return
        if not self.session.has_token():
            self.register()
            return
        self._refreshing = True
        waiting, self._after_refresh = self._after_refresh, []

        def done(devices):
            self._refreshing = False
            try:
                self.show_devices(devices)
                for callback in waiting:
                    callback()
            finally:
                self._next_refresh()     # A display error must not stop the refresh
        self.tasks.run(lambda: api.list_devices(self.session), done, self.refresh_failed)

    def _next_refresh(self):
        if self._after_refresh:     # Asked while a read was already running: read again now
            self.refresh()
        elif self._auto_refresh:
            self._timer.start()

    def refresh_failed(self, error):
        self._refreshing = False
        self.show_status(str(error))
        if getattr(error, "code", "") == "invalid_token":
            self.offer_registration()
        elif self._auto_refresh:
            self._timer.start()

    def offer_registration(self):
        """The token was revoked. Without a yes, nothing more happens until the next Refresh."""
        self._refreshing = True      # No second question while this one is open
        accepted = self.ask(mx("The Freebox no longer accepts this application. Ask for a new authorization?"))
        self._refreshing = False
        if accepted:
            self.register()

    def show_devices(self, devices):
        self.devices = devices
        events = monitor.diff(self._previous or None, devices, time.time())
        # Never forgotten: a device missing from one reading must not come back as a new one
        self._previous = {**(self._previous or {}), **{d.id: d for d in devices}}
        self.events.extendleft(events)
        if events:
            self.events_tab.show_events()
        self.dashboard_tab.update_devices()
        self.map_tab.show_devices(devices)
        self.repeater_tab.update_devices()
        self.update_device_list()
        self.update_info_list()
        self.update_info_buttons()
        if self.statusBar().currentMessage() == lx("Loading..."):
            self.statusBar().clearMessage()

    # Messages
    def show_status(self, message, timeout=10000):
        self.statusBar().showMessage(message, timeout)

    def show_error(self, error):
        QtWidgets.QMessageBox.critical(self, lx("Error"), lx(str(error)))

    display_error = show_error      # Name expected by the table export

    def ask(self, question):
        yes, no = QtWidgets.QMessageBox.StandardButton.Yes, QtWidgets.QMessageBox.StandardButton.No
        return QtWidgets.QMessageBox.question(self, "Freebox Monitor", question, yes | no, no) == yes

    # Actions
    @staticmethod
    def selected_id(table):
        return selected_id(table)

    def open_device_info(self, *_):
        self.show_device_info(selected_id(self.device_list))

    def show_device_info(self, device_id):
        if device_id:
            self.info_devices.selectRow(find_row(self.info_devices, device_id))
            self.show_device()      # No selection signal when it was already selected
        self.tabs.setCurrentWidget(self.info_tab)

    def show_ipv6(self):
        def display(status):
            prefixes = ", ".join(d["prefix"] for d in status.get("delegations", []) if d.get("prefix"))
            note = f"{lx('Delegated prefixes')} : {prefixes}" if status.get("ipv6_enabled") else lx("IPv6 disabled")
            rows = [(d.name, d.mac, ", ".join(a for a, _, _ in d.ipv6_list))
                    for d in self.devices if d.ipv6_list]
            TableDialog(self, lx("IPv6 Devices"), ["Name", "MAC", "IPv6 Address"], rows, note).exec()
        self.tasks.run(lambda: self.session.get("connection/ipv6/config/"), display, self.show_error)

    def show_dns(self):
        rows = [(d.name, d.mac, d.ipv4, d.domain) for d in self.devices if d.domain]
        TableDialog(self, lx("Devices DNS"), ["Name", "MAC", "IP", "DNS Name"], rows).exec()

    def open(self):
        """Shows the window as it was when last closed: maximized or not."""
        self.showMaximized() if LmConf.Maximized else self.show()

    def closeEvent(self, event):
        LmConf.Maximized = self.isMaximized() or self.isFullScreen()
        self._auto_refresh = False
        self._timer.stop()
        self.tasks.stop()
        LmConf.save()
        super().closeEvent(event)
