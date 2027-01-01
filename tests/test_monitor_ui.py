import pytest
from PyQt6 import QtWidgets

from freeboxmonitor.api.devices import Device
from freeboxmonitor.api.session import FreeboxError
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


def nas(**extra):
    return Device(id="a", mac="a", name="nas", active=True, **extra)


def test_a_device_missing_from_one_reading_is_not_new_again(window):
    for reading in ([], [nas()], [], [nas()]):
        window.show_devices(reading)
    assert list(window.events) == []


def test_unreachable_box_is_asked_only_once_by_the_dashboard(window):
    calls = []

    def get(path):
        calls.append(path)
        raise FreeboxError("unreachable", "down")
    window.session.get, window.session.post = get, lambda *a: get("rrd/")
    window.dashboard_tab.load()
    assert len(calls) == 1


def test_dashboard_does_not_queue_a_second_load(window):
    jobs = []
    window.tasks.run = lambda *a: jobs.append(a)
    window.dashboard_tab.load()
    window.dashboard_tab.load()
    assert len(jobs) == 1


def test_failed_history_read_leaves_no_old_curves(window):
    graphs = window.graphs_tab
    window.tabs.setCurrentWidget(graphs)
    window.session.post = lambda *a: (_ for _ in ()).throw(FreeboxError("x", "no"))
    graphs.source.setCurrentIndex(1)
    assert graphs.points == [] and graphs.plot.listDataItems() == [] and window.errors


def test_drawing_again_restores_the_time_range_and_keeps_the_grid(window):
    graphs = window.graphs_tab
    window.tabs.setCurrentWidget(graphs)
    graphs.plot.setXRange(0, 10)
    graphs.load()
    assert graphs.plot.getViewBox().autoRangeEnabled()[0]
    assert graphs.plot.getAxis("left").grid


def test_refreshed_table_keeps_the_selection_and_stays_unsorted(window):
    tab = window.dashboard_tab
    devices = [Device(id=str(i), mac=str(i), name=f"d{i}", active=True, first_seen=2_000_000_000 - i) for i in range(3)]
    window.devices = devices
    tab.update_devices()
    tab.new.selectRow(1)
    window.devices = devices + [Device(id="9", mac="9", name="d9", active=True, first_seen=2_000_000_100)]
    tab.update_devices()
    assert window.selected_id(tab.new) == "1" and not tab.new.isSortingEnabled()


def test_internet_tile_shows_both_addresses_in_the_normal_font(window, monkeypatch):
    monkeypatch.setitem(REPLIES, "connection/", {"state": "up", "ipv4": "1.2.3.4", "ipv6": "2a01::1"})
    window.dashboard_tab.load()
    tile = window.dashboard_tab.tiles["internet"]
    assert tile.text().splitlines()[1:] == ["1.2.3.4", "2a01::1"]
    assert tile.font().pointSizeF() == window.dashboard_tab.font().pointSizeF()


def test_curves_are_antialiased_and_only_internet_rates_are_filled(window):
    graphs = window.graphs_tab
    window.tabs.setCurrentWidget(graphs)
    curves = graphs.plot.listDataItems()
    assert all(c.opts["antialias"] and c.opts["fillLevel"] == 0 for c in curves)
    window.session.post = lambda *a: {"data": [{"time": 1, "temp_t1": 55}]}
    graphs.source.setCurrentIndex(1)
    assert all(c.opts["antialias"] and c.opts["fillLevel"] is None for c in graphs.plot.listDataItems())


def test_temperatures_and_ports_are_smoothed_on_screen_only(window):
    graphs = window.graphs_tab
    window.session.post = lambda *a: {"data": [{"time": t, "temp_t1": v, "rate_down": v, "rate_up": 0}
                                               for t, v in enumerate((50, 50, 60, 50, 50))]}
    window.tabs.setCurrentWidget(graphs)
    assert max(graphs.plot.listDataItems()[0].getData()[1]) == 60      # Internet rates stay as measured
    graphs.source.setCurrentIndex(1)
    assert max(graphs.plot.listDataItems()[0].getData()[1]) < 60 and graphs.points[2]["temp_t1"] == 60
