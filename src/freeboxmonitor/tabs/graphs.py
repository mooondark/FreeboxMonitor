"""Graph tab: the history kept by the box."""
import csv

from PyQt6 import QtWidgets

from freeboxmonitor.api import monitor
from freeboxmonitor.app.lang import lx
from freeboxmonitor.tabs import chart
from freeboxmonitor.tabs.settings import SettingsTab

TAB_NAME = "graphTab"
SMOOTHING = 5       # Measures averaged together
SOURCES = [("Internet rate", "net"), ("Temperatures (°C)", "temp"), ("Switch ports", "switch")]
PERIODS = [("1 hour", 3600), ("1 day", 86400), ("7 days", 7 * 86400), ("30 days", 30 * 86400)]


class GraphTab(SettingsTab):
    def __init__(self, window):
        super().__init__(window, TAB_NAME)
        self.points = []
        self.source, self.period = QtWidgets.QComboBox(), QtWidgets.QComboBox()
        for combo, entries in ((self.source, SOURCES), (self.period, PERIODS)):
            for label, value in entries:
                combo.addItem(lx(label), value)
            combo.currentIndexChanged.connect(lambda _: self.load())
        self.plot = chart.new_chart()

        top = QtWidgets.QHBoxLayout()
        top.addWidget(self.source)
        top.addWidget(self.period)
        top.addStretch(1)
        box = QtWidgets.QVBoxLayout(self)
        box.addLayout(top)
        box.addWidget(self.plot, 1)
        box.addLayout(self.button_bar((("Refresh", "refresh", self.load), ("Export...", "export", self.export_click))))
        self.decorate()

    def choice(self):
        return self.source.currentData(), self.period.currentData()

    def load(self):
        db, seconds = choice = self.choice()        # Read here, not from the worker thread
        self.points = []
        self.plot.clear()
        self.plot.getPlotItem().legend.clear()
        self.window_.tasks.run(lambda: (choice, monitor.history(self.window_.session, db, seconds)),
                               self.show_data, self.window_.show_error)

    def show_data(self, data):
        (db, seconds), points = data
        if (db, seconds) != self.choice():
            return      # Answer to a previous choice
        self.points = points
        data = monitor.series(db, points)
        if db != "net":     # Displayed only: the export keeps the measured values
            data = {label: (times, monitor.smooth(values, SMOOTHING)) for label, (times, values) in data.items()}
        chart.draw(self.plot, data, bytes_rate=db != "temp", filled=db == "net")

    def export_click(self):
        if not self.points:
            return
        path = QtWidgets.QFileDialog.getSaveFileName(self, lx("Save File"), "graph.csv", "*.csv")[0]
        if not path:
            return
        columns = ["time"] + sorted(k for k in self.points[0] if k != "time")
        try:
            with open(path, "w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, columns, delimiter=";", extrasaction="ignore")
                writer.writeheader()
                writer.writerows(self.points)
        except OSError as e:
            self.window_.show_error(e)
