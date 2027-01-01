"""Main window: sidebar, tabs and periodic refresh."""
from PyQt6 import QtCore, QtGui, QtWidgets

from freeboxmonitor.api import devices as api
from freeboxmonitor.app.LmConfig import LmConf
from freeboxmonitor.app.LmIcons import LmIcon
from freeboxmonitor.app.LmSidebar import LmSidebar, LmPageHeader, LmTabWidget
from freeboxmonitor.app.lang import lx, mx
from freeboxmonitor.app.tasks import Tasks
from freeboxmonitor.dlg.network import TableDialog
from freeboxmonitor.tabs import device_info, device_list
from freeboxmonitor.tabs.common import find_row, selected_id

REFRESH_MS = 3000


class CursorTask:
    """Busy cursor, as expected by the table export."""
    def start(self, message):
        QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.CursorShape.WaitCursor)

    def end(self):
        QtWidgets.QApplication.restoreOverrideCursor()


class MainWindow(QtWidgets.QMainWindow, device_list.DeviceListTab, device_info.DeviceInfoTab):
    def __init__(self, session, names, start=True):
        super().__init__()
        self.session, self.names = session, names
        self.devices = []
        self.tasks = Tasks(self)
        self._task = CursorTask()
        self._refreshing = False
        self._after_refresh = []
        self._proposed_names = False
        self.setWindowTitle("Freebox Monitor")
        self.setWindowIcon(QtGui.QIcon(LmIcon.AppIconPixmap))
        self.resize(1500, 800)
        self.statusBar()

        self.tabs = LmTabWidget(self, objectName="tabWidget")
        self.create_device_list_tab()
        self.create_device_info_tab()
        groups = [(lx("Monitoring"), {device_list.TAB_NAME: "monitor", device_info.TAB_NAME: "info"}), ("", {})]
        sidebar = LmSidebar(self.tabs, groups)
        central = QtWidgets.QWidget(self, objectName="centralWidget")
        hbox = QtWidgets.QHBoxLayout(central)
        hbox.setContentsMargins(0, 0, 0, 0)
        hbox.setSpacing(0)
        page = QtWidgets.QVBoxLayout()
        page.addWidget(LmPageHeader(self.tabs))
        page.addWidget(self.tabs, 1)
        hbox.addWidget(sidebar)
        hbox.addLayout(page, 1)
        self.setCentralWidget(central)

        self._timer = QtCore.QTimer(self, singleShot=True, interval=REFRESH_MS)
        self._timer.timeout.connect(self.refresh)
        self._auto_refresh = start
        self.names_warning = QtWidgets.QLabel(names.error)
        self.statusBar().addPermanentWidget(self.names_warning)
        if start:
            QtCore.QTimer.singleShot(0, self.connect_box)

    # Connection & refresh
    def connect_box(self):
        self.show_status(lx("Loading..."))
        self.refresh()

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
            self.show_devices(devices)
            for callback in waiting:
                callback()
            self._next_refresh()
        self.tasks.run(lambda: api.list_devices(self.session), done, self.refresh_failed)

    def _next_refresh(self):
        if self._after_refresh:     # Asked while a read was already running: read again now
            self.refresh()
        elif self._auto_refresh:
            self._timer.start()

    def refresh_failed(self, error):
        self._refreshing = False
        self.show_status(str(error))
        if self._auto_refresh:
            self._timer.start()

    def show_devices(self, devices):
        self.devices = devices
        self.update_device_list()
        self.update_info_list()
        self.update_info_buttons()
        if not self._proposed_names and devices:
            self._proposed_names = True
            self.statusBar().clearMessage()
            if self._auto_refresh and not len(self.names) and not self.names.error:
                self.assign_names_click()

    # Messages
    def show_status(self, message, timeout=10000):
        self.statusBar().showMessage(message, timeout)

    def show_error(self, error):
        QtWidgets.QMessageBox.critical(self, lx("Error"), lx(str(error)))

    display_error = show_error      # Name expected by the table export

    def ask(self, question):
        return QtWidgets.QMessageBox.question(self, "Freebox Monitor", question) == \
            QtWidgets.QMessageBox.StandardButton.Yes

    # Actions
    @staticmethod
    def selected_id(table):
        return selected_id(table)

    def open_device_info(self, *_):
        device_id = selected_id(self.device_list)
        if device_id:
            self.info_devices.selectRow(find_row(self.info_devices, device_id))
            self.show_device()      # No selection signal when it was already selected
        self.tabs.setCurrentWidget(self.info_tab)

    def store_names(self, pairs):
        try:
            for mac, name in pairs:
                self.names.set(mac, name)
        except OSError as e:
            self.show_error(e)
        self.show_devices(self.devices)
        self.show_device()

    def assign_names_click(self):
        unknown = [(d.mac, d.name) for d in self.devices if d.mac and d.name and not self.names.get(d.mac)]
        if unknown and self.ask(mx("Give the Freebox name as local name to all unknown devices?")):
            self.store_names(unknown)

    def show_ipv6(self):
        def display(status):
            prefixes = ", ".join(d["prefix"] for d in status.get("delegations", []) if d.get("prefix"))
            note = f"{lx('Delegated prefixes')} : {prefixes}" if status.get("ipv6_enabled") else lx("IPv6 disabled")
            rows = [(self.names.get(d.mac) or d.name, d.mac, ", ".join(a for a, _, _ in d.ipv6_list))
                    for d in self.devices if d.ipv6_list]
            TableDialog(self, lx("IPv6 Devices"), ["Name", "MAC", "IPv6 Address"], rows, note).exec()
        self.tasks.run(lambda: self.session.get("connection/ipv6/config/"), display, self.show_error)

    def show_dns(self):
        rows = [(self.names.get(d.mac) or d.name, d.mac, d.ipv4, d.domain) for d in self.devices if d.domain]
        TableDialog(self, lx("Devices DNS"), ["Name", "MAC", "IP", "DNS Name"], rows).exec()

    def closeEvent(self, event):
        self._auto_refresh = False
        self._timer.stop()
        self.tasks.stop()
        LmConf.save()
        super().closeEvent(event)
