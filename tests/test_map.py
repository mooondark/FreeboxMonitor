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
    root = netmap.build_tree([dev("tv", "Port 2"), dev("phone", "Box - Wi-Fi 5G"), dev("lost", "Box"),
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
    root = netmap.build_tree([host, dev("tab", "Salon - Wi-Fi 5G"), dev("pc", "Salon")])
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
    window.show_devices([dev("tv", "Port 2"), dev("pc", "Box - Wi-Fi 5G")])
    assert view._items["tv"].pos() == moved
    LmConfig.LmConf.MapPositions = {}
    LmConfig.LmConf.load()
    assert any(k.startswith("tv|") for k in LmConfig.LmConf.MapPositions)
    window.map_tab.reset_click()
    assert view._items["tv"].pos() != moved


def test_box_ports_wear_the_box_colour_and_ethernet_starts_after_them():
    from freeboxmonitor.tabs import mapview as mv
    root = netmap.build_tree([dev("tv", "Port 2"), dev("a", "Port 1"), dev("b", "Port 1"), dev("lost", "Box")])
    nodes = {n._name: n for n in root.walk()}
    for name in ("Ethernet", "Port 1", "Port 2"):
        assert nodes[name]._link == mv.LINK_BOX
    assert nodes["Port 2"]._icon == "ethernet-port"
    assert {nodes[n]._link for n in ("tv", "Switch", "a", "b", "lost")} == {mv.LINK_ETHERNET}


STATUS = [{"id": 9999, "link": "up", "speed": "10000"}, {"id": 1, "link": "up", "speed": "2500"},
          {"id": 3, "link": "down", "speed": "10"}]


class PortBox:
    permissions = {}

    def has_token(self):
        return True

    def get(self, path):
        if path == "switch/status/":
            return STATUS
        assert path != "switch/port/3/stats/", "no counters asked for a port which is down"
        return {"rx_good_bytes": 2048, "tx_bytes": 5 * 1024 ** 3}


def test_ports_are_read_with_speed_state_and_counters():
    from freeboxmonitor.api import devices
    assert devices.ports(PortBox()) == [("Port 1", True, "2.5G", 2048, 5 * 1024 ** 3), ("Port 3", False, "10M", None, None),
                                        ("Port SFP+", True, "10G", 2048, 5 * 1024 ** 3)]


def test_port_and_ethernet_tooltips(window):    # noqa: F811
    from freeboxmonitor.api import devices
    ports = devices.ports(PortBox())
    nodes = {n._name: n for n in netmap.build_tree([dev("tv", "Port 1")], ports).walk()}
    assert nodes["Port 1"]._tooltip.split("\n") == ["Port 1", "Mode : 2.5G", "Octets reçus : 2.0 KB",
                                                    "Octets émis : 5.0 GB"]
    assert nodes["Ethernet"]._tooltip.split("\n") == ["Port 1 : actif", "Port 3 : inactif", "Port SFP+ : actif"]
    assert {n._name: n for n in netmap.build_tree([dev("tv", "Port 1")]).walk()}["Port 1"]._tooltip == "Port 1"


def test_map_reads_the_ports_only_while_shown(app):    # noqa: F811
    from freeboxmonitor.main_window import MainWindow
    window = MainWindow(PortBox(), start=False)
    reads = []
    window.tasks.run = lambda work, done, failed, write=False: reads.append(1) or done(work())
    window.map_tab.show_devices([dev("tv", "Port 1")])
    assert reads == []
    window.show()
    window.tabs.setCurrentWidget(window.map_tab)
    assert reads and "2.5G" in window.map_tab.view._items["#BOX#/Port 1"].toolTip()
    window.close()


def test_legend_texts_have_room_to_spare(window):    # noqa: F811
    from PyQt6 import QtWidgets
    legend = window.map_tab.view._panels[0][0]
    labels = [label for label in legend.findChildren(QtWidgets.QLabel) if label.text()]
    assert len(labels) == 4
    assert all(label.minimumWidth() >= label.fontMetrics().horizontalAdvance(label.text()) + 6 for label in labels)


def test_a_repeater_name_with_a_hyphen_stays_whole():
    host = dev("r", "Port 1", repeater="Salon - haut")
    root = netmap.build_tree([host, dev("tab", "Salon - haut - Wi-Fi 5G"), dev("pc", "Salon - haut")])
    assert {"Salon - haut", "5 GHz", "tab", "pc"} <= {n._name for n in root.walk()}


class InfoBox(PortBox):
    def get(self, path):
        replies = {"system/": {"model_info": {"pretty_name": "Freebox Ultra"}, "firmware_version": "4.9",
                               "serial": "123", "uptime": "2 jours"},
                   "connection/": {"state": "up", "media": "ftth", "ipv4": "1.2.3.4", "ipv6": "2a01::1"},
                   "connection/ftth/": {"sfp_pwr_rx": -1850, "sfp_pwr_tx": 210},
                   "lan/config/": {"ip": "192.168.1.254", "mode": "router", "name": "Freebox"}}
        return replies[path] if path in replies else super().get(path)


def test_box_tooltip_repeats_the_freebox_information(app):    # noqa: F811
    from freeboxmonitor.main_window import MainWindow
    window = MainWindow(InfoBox(), start=False)
    window.tasks.run = lambda work, done, failed, write=False: done(work())
    window.map_tab.show_devices([dev("tv", "Port 1")])
    window.map_tab.load()
    assert window.map_tab.view._items["#BOX#"].toolTip().split("\n") == [
        "Modèle : Freebox Ultra", "Firmware : 4.9", "Allumée depuis : 2 jours", "Internet : up",
        "Type de ligne : ftth", "Adresse IPv4 : 1.2.3.4", "Adresse IPv6 : 2a01::1",
        "Puissance optique reçue : -18.50 dBm", "Puissance optique émise : 2.10 dBm",
        "Adresse de la box : 192.168.1.254", "Mode : router"]
    window.close()


def test_device_tooltip_gives_its_local_and_first_reachable_public_ipv6():
    host = dev("tv", "Port 1", ipv4="192.168.1.9", ipv6_local="fe80::1",
               ipv6_list=[("fe80::1", True, True), ("fd00::2", True, True), ("2a01::dead", False, True),
                          ("2a01::5", True, False), ("2a01::7", True, True), ("2a01::8", True, True)])
    tooltip = {n._name: n for n in netmap.build_tree([host, dev("pc", "Port 1")]).walk()}
    assert tooltip["tv"]._tooltip.split("\n")[-2:] == ["IPv6 locale : fe80::1", "IPv6 publique : 2a01::7"]
    assert "IPv6" not in tooltip["pc"]._tooltip
