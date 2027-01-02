import json

from freeboxmonitor.api import devices
from freeboxmonitor.app import LmConfig, LmTools
from freeboxmonitor.tabs import netmap
from test_map import dev
from test_ui import app, window      # noqa: F401  (pytest fixtures)


class Box:
    def __init__(self, **replies):
        self.replies = replies

    def get(self, path):
        return self.replies.get(path, [])


def test_repeater_without_any_client_is_still_a_repeater():
    host = {"id": "r", "l2ident": {"id": "AA"}, "host_type": "freebox_wifi", "active": True,
            "access_point": {"type": "gateway", "connectivity_type": "ethernet"}}
    session = Box(**{"lan/browser/pub/": [host], "repeater/": [{"main_mac": "AA", "name": "Salon"}]})
    assert devices.list_devices(session)[0].repeater == "Salon"


def test_a_repeating_error_is_logged_once_an_hour(caplog, monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(LmTools.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(LmTools, "_logged", {})
    for address in ("0x1a2b", "0x3c4d"):        # requests puts object addresses in its messages
        LmTools.error("switch/status/", f"<Connection at {address}> refused")
    LmTools.error("repeater/", "refused")
    assert len(caplog.records) == 2
    now[0] += 3601
    LmTools.error("repeater/", "refused")
    assert len(caplog.records) == 3


def test_map_position_survives_the_switch_disappearing_and_coming_back(window, tmp_path, monkeypatch):    # noqa: F811
    monkeypatch.setattr(LmConfig, "CONFIG_DIR", str(tmp_path))
    monkeypatch.setattr(LmConfig, "CONFIG_FILE", str(tmp_path / "c.txt"))
    both = [dev("a", "Port 1"), dev("b", "Port 1")]
    window.show_devices(both)
    view = window.map_tab.view
    view._items["a"].setPos(view._items["a"].pos() + netmap.QtCore.QPointF(333, 77))
    view.save_offsets()
    offset = lambda: view._items["a"].pos() - view._items["a"]._links[0]._parent_item.pos()
    chosen = offset()
    window.show_devices(both[:1])       # b sleeps: no more switch
    window.show_devices(both)
    assert offset() == chosen


def test_config_is_replaced_whole_and_a_failure_is_only_logged(tmp_path, monkeypatch, caplog):
    path = tmp_path / "c.txt"
    monkeypatch.setattr(LmConfig, "CONFIG_DIR", str(tmp_path))
    monkeypatch.setattr(LmConfig, "CONFIG_FILE", str(path))
    monkeypatch.setattr(LmTools, "_logged", {})
    path.write_text('{"DarkTheme": true}')

    def fail(*a):
        raise OSError("disk full")
    monkeypatch.setattr(LmConfig.json, "dump", fail)
    LmConfig.LmConf.save()
    assert json.loads(path.read_text()) == {"DarkTheme": True} and "disk full" in caplog.text
    assert [p.name for p in tmp_path.iterdir()] == ["c.txt"]
