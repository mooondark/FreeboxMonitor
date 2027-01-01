import os

os.environ["QT_QPA_PLATFORM"] = "offscreen"

import pytest
from PyQt6 import QtCore, QtWidgets

from freeboxmonitor.api.devices import Device
from freeboxmonitor.api.session import FreeboxError
from freeboxmonitor.app import LmConfig
from freeboxmonitor.app.names import NameTable
from freeboxmonitor.main_window import MainWindow
from freeboxmonitor.tabs.device_list import Col

NAS = Device(id="ether-1", mac="AA:BB:CC:00:00:01", name="nas", active=True, ipv4="192.168.1.20")
TV = Device(id="ether-2", mac="AA:BB:CC:00:00:02", name="tv")


class Session:
    permissions = {}

    def has_token(self):
        return True


@pytest.fixture(scope="session")
def app():
    application = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    LmConfig.set_application_style()
    return application


@pytest.fixture
def window(app, tmp_path):
    names = NameTable(str(tmp_path / "names.txt"))
    names.set(NAS.mac, "My NAS")
    return MainWindow(Session(), names, start=False)


def text(window, row, col):
    item = window.device_list.item(row, col)
    return item.text() if item else ""


def row_of(window, device):
    return next(r for r in range(window.device_list.rowCount()) if text(window, r, Col.Key) == device.id)


def test_inactive_device_is_listed_with_empty_cells_and_unknown_name(window):
    window.show_devices([NAS, TV])
    row = row_of(window, TV)
    assert [text(window, row, c) for c in (Col.Name, Col.IP, Col.Link, Col.Rx)] == ["INCONNU", "", "", ""]
    assert text(window, row_of(window, NAS), Col.Name) == "My NAS"


def test_refresh_keeps_sort_and_selection_and_drops_vanished_devices(window):
    window.show_devices([NAS, TV])
    window.device_list.sortItems(Col.FbxName, QtCore.Qt.SortOrder.DescendingOrder)
    window.device_list.selectRow(row_of(window, NAS))
    other = Device(id="ether-3", mac="AA:BB:CC:00:00:03", name="zz")
    window.show_devices([other, NAS])
    assert [text(window, r, Col.FbxName) for r in range(window.device_list.rowCount())] == ["zz", "nas"]
    assert window.selected_id(window.device_list) == NAS.id


def test_unreachable_box_keeps_the_list_and_tells_in_status_bar(window):
    window.show_devices([NAS])
    window.refresh_failed(FreeboxError("unreachable", "Freebox: down"))
    assert window.device_list.rowCount() == 1
    assert "down" in window.statusBar().currentMessage()


def test_device_info_shows_the_selected_device(window):
    window.show_devices([NAS, TV])
    window.device_list.selectRow(row_of(window, NAS))
    window.open_device_info()
    values = [window.info_attributes.item(r, 1).text() for r in range(window.info_attributes.rowCount())]
    assert NAS.mac in values and "My NAS" in values
    assert not window.block_button.isEnabled()      # No parental control permission
