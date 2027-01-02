from PyQt6 import QtCore

from freeboxmonitor.api.devices import Device, parse_host
from freeboxmonitor.app import LmConfig
from freeboxmonitor.tabs import netmap
from test_ui import app, window      # noqa: F401  (pytest fixtures)


def dev(name, link, **more):
    return Device(id=name, mac=name, name=name, active=True, link=link, **more)


def shape(node):
    return {c._name: shape(c) for c in node._children}


def test_devices_hang_from_their_port_or_band():
    root = netmap.build_tree([dev("tv", "Port 2"), dev("phone", "Box · Wi-Fi 5G"), dev("lost", "Box"),
                              Device(id="off", name="off", link="Port 1")])
    assert shape(root) == {"Wifi": {"5 GHz": {"phone": {}}}, "Ethernet": {"Port 2": {"tv": {}}}, "lost": {}}


def test_several_devices_behind_a_port_mean_a_switch():
    root = netmap.build_tree([dev("a", "Port 1"), dev("b", "Port 1")])
    assert shape(root) == {"Ethernet": {"Port 1": {"Switch": {"a": {}, "b": {}}}}}
    # The box calls many things "networking_device" (a home automation server too): never taken for the switch
    root = netmap.build_tree([dev("ha", "Port 1", type="networking_device"), dev("b", "Port 1")])
    assert shape(root) == {"Ethernet": {"Port 1": {"Switch": {"b": {}, "ha": {}}}}}


def test_repeater_carries_its_devices_even_when_listed_inactive():
    host = Device(id="r", mac="R", name="rep host", link="", repeater="Salon")
    root = netmap.build_tree([host, dev("tab", "Salon · Wi-Fi 5G"), dev("pc", "Salon")])
    assert shape(root) == {"Salon": {"5 GHz": {"tab": {}}, "pc": {}}}
    wired = Device(id="r", mac="R", name="rep", active=True, link="Port 2", repeater="Salon")
    assert shape(netmap.build_tree([wired, dev("pc", "Salon")])) == {"Ethernet": {"Port 2": {"Salon": {"pc": {}}}}}


def test_repeater_host_is_recognised_by_its_mac():
    assert parse_host({"id": "x", "l2ident": {"id": "aa:bb"}}, repeaters={"AA:BB": "Salon"}).repeater == "Salon"


def test_map_shows_counts_and_opens_the_double_clicked_device(window):    # noqa: F811
    window.show_devices([dev("tv", "Port 2"), dev("nas", "Port 2")])
    tab = window.map_tab
    assert "2" in tab.counts.text() and {"tv", "nas"} <= set(tab.view._items)
    tab.view._device_double_clicked.emit("nas")
    assert window.tabs.currentWidget() is window.info_tab


def test_moved_node_stays_where_the_user_left_it(window, tmp_path, monkeypatch):    # noqa: F811
    monkeypatch.setattr(LmConfig, "CONFIG_DIR", str(tmp_path))
    monkeypatch.setattr(LmConfig, "CONFIG_FILE", str(tmp_path / "c.txt"))
    monkeypatch.setattr(LmConfig.LmConf, "MapPositions", {})
    window.show_devices([dev("tv", "Port 2")])
    view = window.map_tab.view
    item = view._items["tv"]
    view.start_drag(item)
    item.setPos(item.pos() + QtCore.QPointF(300, 40))
    view.drag_branch(item, QtCore.QPointF(300, 40))
    view.end_drag()
    moved = item.pos()
    window.show_devices([dev("tv", "Port 2"), dev("pc", "Box · Wi-Fi 5G")])
    assert view._items["tv"].pos() == moved
    LmConfig.LmConf.MapPositions = {}
    LmConfig.LmConf.load()
    assert any(k.startswith("tv|") for k in LmConfig.LmConf.MapPositions)
    window.map_tab.reset_click()
    assert view._items["tv"].pos() != moved
