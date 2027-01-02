import json

import pytest

from freeboxmonitor.api.devices import Device
from freeboxmonitor.app import LmConfig
from freeboxmonitor.app.LmTheme import LmTheme
from freeboxmonitor.tabs.device_list import Col
from test_ui import app, window      # noqa: F401  (pytest fixtures)


@pytest.fixture
def config(tmp_path, monkeypatch):
    path = tmp_path / "Config.txt"
    monkeypatch.setattr(LmConfig, "CONFIG_DIR", str(tmp_path))
    monkeypatch.setattr(LmConfig, "CONFIG_FILE", str(path))
    monkeypatch.setattr(LmConfig.LmConf, "DarkTheme", False)
    yield path
    LmConfig.LmConf.DarkTheme = False
    LmConfig.set_application_style()


def test_light_without_config_file_even_on_a_dark_windows(app, config):    # noqa: F811
    LmConfig.LmConf.load()
    LmConfig.set_application_style()
    assert not LmTheme.Dark


def test_moon_switches_to_dark_everywhere_and_is_remembered(window, config):    # noqa: F811
    window.show_devices([Device(id="a", mac="a", name="tv", active=True, type="television", link="Port 2")])
    light = window.device_list.item(0, Col.Type).icon().pixmap(32, 32).toImage()
    sun, moon = window.sidebar.theme_buttons
    assert sun.isChecked() and not moon.isChecked()
    moon.click()
    assert LmTheme.Dark and moon.isChecked() and not sun.isChecked()
    assert window.device_list.item(0, Col.Type).icon().pixmap(32, 32).toImage() != light
    axis = window.graphs_tab.plot.getAxis("bottom")
    assert axis.textPen().color() == LmTheme.color("muted")
    assert json.loads(config.read_text())["DarkTheme"] is True
    LmConfig.LmConf.DarkTheme = False
    LmConfig.LmConf.load()
    assert LmConfig.LmConf.DarkTheme
    sun.click()
    assert not LmTheme.Dark and sun.isChecked()


def test_button_icons_are_repainted_with_the_theme(window, config):    # noqa: F811
    from PyQt6 import QtWidgets
    buttons = [b for b in window.tabs.findChildren(QtWidgets.QPushButton) if not b.icon().isNull()]
    assert buttons
    light = [b.icon().pixmap(20, 16).toImage() for b in buttons]
    window.sidebar.theme_buttons[1].click()
    assert all(b.icon().pixmap(20, 16).toImage() != before for b, before in zip(buttons, light))
