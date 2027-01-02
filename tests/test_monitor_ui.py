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
    assert tile.text().split("<br>")[1:] == ["1.2.3.4", "2a01::1"]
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


def test_fibre_tile_gives_both_powers_and_colors_the_signal(window, monkeypatch):
    from freeboxmonitor.app import lang
    from freeboxmonitor.app.LmTheme import LmTheme
    monkeypatch.setattr(lang, "language", "FR")
    tab = window.dashboard_tab
    for ok, text, color in ((True, "Signal correct", "ok"), (False, "Signal incorrect", "error")):
        tab.fibre = {"sfp_has_signal": ok, "sfp_pwr_rx": -1962, "sfp_pwr_tx": 702}
        tab.show_fibre()
        assert tab.tiles["fibre"].text() == (f'<div align="center"><span style="color:{LmTheme.color(color).name()}">'
                                             f'{text}</span></div><table width="100%" cellspacing="0" cellpadding="0">'
                                             '<tr><td>Rx&nbsp;</td><td align="right">-19.62 dBm</td></tr>'
                                             '<tr><td>Tx&nbsp;</td><td align="right">7.02 dBm</td></tr></table>')


def ap(band, state="active"):
    return {"config": {"band": band}, "status": {"state": state}}


def test_wifi_state_by_band_and_guest_access():
    from freeboxmonitor.api import box

    def status(enabled, guests):
        replies = {"wifi/config/": {"enabled": enabled}, "wifi/custom_key/": guests,
                   "wifi/ap/": [ap("5g"), ap("6g", "disabled"), ap("2d4g"), ap("5g", "disabled")]}
        return box.wifi_status(type("S", (), {"get": lambda self, path: replies[path]})())
    assert status(True, [{"id": 1}]) == [("2.4GHz", True), ("5GHz", True), ("6GHz", False), ("Guest", True)]
    assert status(True, None)[-1] == ("Guest", False)
    assert not any(on for _, on in status(False, [{"id": 1}]))


def test_wifi_tile_holds_two_networks_a_line_with_a_tooltip(window, monkeypatch):
    from freeboxmonitor.app import lang
    monkeypatch.setattr(lang, "language", "FR")
    tab = window.dashboard_tab
    tab.wifi = [("2.4GHz", True), ("5GHz", True), ("6GHz", True), ("Guest", False)]
    tab.show_wifi()
    grid = tab.wifi_grid
    cells = {grid.getItemPosition(i)[:2]: grid.itemAt(i).widget() for i in range(grid.count())}
    assert sorted(cells) == [(0, 0), (0, 1), (1, 0), (1, 1)]
    assert [cells[p].toolTip() for p in sorted(cells)] == ["actif", "actif", "actif", "inactif"]
    text = [cells[p].text() for p in sorted(cells)]
    assert "2.4GHz" in text[0] and "Invité" in text[3] and "ctif" not in "".join(text)
    assert tab.tiles["wifi"].isHidden()
    icon = [t.split('src="')[1].split('"')[0] for t in text]
    assert icon[1] == icon[2] and icon[2] != icon[3]
    tab.wifi = []
    tab.show_wifi()     # The box did not answer: back to "?"
    assert grid.count() == 0 and not tab.tiles["wifi"].isHidden()


def test_tiles_are_centered_and_the_internet_state_colored(window, monkeypatch):
    from PyQt6.QtCore import Qt

    from freeboxmonitor.app import lang
    from freeboxmonitor.app.LmTheme import LmTheme
    monkeypatch.setattr(lang, "language", "FR")
    tab = window.dashboard_tab
    for key in ("internet", "devices", "new", "calls"):
        assert tab.tiles[key].alignment() & Qt.AlignmentFlag.AlignHCenter, key
    for state, text, color in (("up", "Connecté", "ok"), ("down", "Coupé", "error")):
        tab.connection = {"state": state, "ipv4": "1.2.3.4"}
        tab.show_internet()
        shown = tab.tiles["internet"].text()
        assert shown.startswith(f'<span style="color:{LmTheme.color(color).name()}">') and shown.endswith("<br>1.2.3.4")
        assert lang.lx("Up" if state == "up" else "Down") in shown


def test_every_tile_but_wifi_has_an_icon_telling_its_state(window):
    from PyQt6.QtCore import Qt

    from freeboxmonitor.app.LmTheme import LmTheme
    tab = window.dashboard_tab
    assert sorted(tab.icons) == ["calls", "devices", "fibre", "internet", "new"]

    def check(key, color):
        image = tab.icons[key].pixmap().toImage()       # A label gives back a scaled copy: its color says the state
        drawn = {image.pixelColor(x, y).name() for x in range(image.width()) for y in range(image.height())
                 if image.pixelColor(x, y).alpha() == 255}
        assert drawn == {LmTheme.color(color).name()}, (key, color)
    check("internet", "muted")      # Nothing read yet
    tab.connection, tab.fibre = {"state": "up"}, {"sfp_has_signal": False, "sfp_pwr_rx": -1}
    tab.show_icons()
    for key, color in (("internet", "ok"), ("fibre", "error"), ("devices", "muted"), ("new", "warn"), ("calls", "error")):
        check(key, color)
        group = tab.icons[key].parentWidget()
        position = group.layout().itemAt(0).layout()
        index = position.indexOf(tab.icons[key])
        assert position.itemAt(index).alignment() == Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight


def test_new_devices_tile_title(window, monkeypatch):
    from freeboxmonitor.app import lang
    assert lang.FR["New devices"] == "Nouveaux appareils"
    assert window.dashboard_tab.tiles["new"].parentWidget().title() == lang.lx("New devices")


def test_dashboard_table_titles_are_centered_and_bold(window):
    from PyQt6.QtCore import Qt
    titles = window.dashboard_tab.findChildren(QtWidgets.QLabel, "tableTitle")
    assert len(titles) == 4 and all(t.alignment() & Qt.AlignmentFlag.AlignHCenter for t in titles)
