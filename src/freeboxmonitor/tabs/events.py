"""Events tab: what changed since the application started."""
import time

from PyQt6 import QtWidgets

from freeboxmonitor.app.lang import lx
from freeboxmonitor.tabs.common import item, selected_id
from freeboxmonitor.tabs.settings import SettingsTab

TAB_NAME = "eventsTab"


class EventsTab(SettingsTab):
    def __init__(self, window):
        super().__init__(window, TAB_NAME)
        self.table = self.make_table([("Time", 150), ("Name", 260), ("Event", 150), ("Detail", 300)])
        self.table.doubleClicked.connect(lambda _: self.open_device())
        box = QtWidgets.QVBoxLayout(self)
        box.addWidget(QtWidgets.QLabel(lx("Events are detected while the application is running.")))
        box.addWidget(self.table, 1)

    def load(self):
        pass        # Filled as events happen

    def show_events(self):
        self.fill(self.table, [[e.device_id, item(time.strftime("%d/%m/%Y %H:%M:%S", time.localtime(e.time)), e.time),
                                e.name, lx(e.kind), e.detail] for e in self.window_.events])

    def open_device(self):
        self.window_.show_device_info(selected_id(self.table))
