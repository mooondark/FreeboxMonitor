import pytest
from PyQt6 import QtWidgets

from freeboxmonitor.api.devices import Device
from freeboxmonitor.main_window import MainWindow
from test_ui import Inline, app  # noqa: F401 (app is a fixture)

REPLIES = {
    "connection/": {"state": "up", "media": "ftth", "ipv4": "1.2.3.4", "rate_down": 10, "rate_up": 2},
    "connection/ftth/": {"sfp_has_signal": True, "sfp_pwr_rx": -1962, "sfp_pwr_tx": 702},
    "system/": {"firmware_version": "4.9.1", "uptime": "2 jours", "model_info": {"pretty_name": "Freebox v9"},
                "sensors": [], "fans": []},
    "repeater/": [{"name": "Salon", "firmware_version": "1.2"}],
    "wifi/config/": {"enabled": True}, "call/log/": [], "lan/config/": {"ip": "192.168.1.254", "name": "Freebox"},
}


class Box:
    permissions = {}

    def has_token(self):
        return True

    def get(self, path):
        return REPLIES[path]

    def post(self, path, body):
        assert path == "rrd/"       # The only "write" allowed here is a history read
        return {"data": [{"time": body["date_end"] - 60, "rate_down": 100, "rate_up": 5}]}


@pytest.fixture
def window(app):
    w = MainWindow(Box(), start=False)
    w.tasks, w.errors = Inline(), []
    w.show_error = lambda e: w.errors.append(str(e))
    return w


def cells(table):
    return [table.item(r, c).text() for r in range(table.rowCount()) for c in range(1, table.columnCount())]


def test_dashboard_is_the_first_tab_and_shows_box_and_devices(window):
    assert window.tabs.widget(0) is window.dashboard_tab
    window.show_devices([Device(id="a", mac="a", name="nas", active=True)])
    window.dashboard_tab.load()
    tiles = window.dashboard_tab.tiles
    assert tiles["devices"].text() == "1 / 1" and "-19.62" in tiles["fibre"].text()
    assert "1.2" in cells(window.dashboard_tab.versions) and window.errors == []


def test_events_appear_and_open_the_device(window):
    window.show_devices([Device(id="a", mac="a", name="nas", active=True)])
    window.show_devices([Device(id="a", mac="a", name="nas", active=False)])
    table = window.events_tab.table
    assert table.rowCount() == 1 and "Déconnexion" in cells(table)
    table.selectRow(0)
    window.events_tab.open_device()
    assert window.tabs.currentWidget() is window.info_tab
    assert window.selected_id(window.info_devices) == "a"


def test_graph_tab_draws_and_exports(window, tmp_path, monkeypatch):
    window.tabs.setCurrentWidget(window.graphs_tab)
    assert len(window.graphs_tab.plot.listDataItems()) == 2
    path = tmp_path / "g.csv"
    monkeypatch.setattr(QtWidgets.QFileDialog, "getSaveFileName", lambda *a: (str(path), ""))
    window.graphs_tab.export_click()
    assert path.read_text(encoding="utf-8").splitlines()[0] == "time;rate_down;rate_up"


def test_freebox_infos_are_listed(window):
    window.tabs.setCurrentWidget(window.boxinfo_tab)
    values = cells(window.boxinfo_tab.table)
    assert "Freebox v9" in values and "192.168.1.254" in values and "7.02 dBm" in values
