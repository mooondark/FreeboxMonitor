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


class Inline:
    """Runs the box calls immediately, so tests see their outcome."""
    def run(self, work, on_success, on_error):
        try:
            result = work()
        except Exception as e:
            on_error(e)
        else:
            on_success(result)

    def stop(self):
        pass


def test_corrupted_names_message_stays_visible_after_loading(app, tmp_path):
    (tmp_path / "names.txt").write_text("{broken")
    window = MainWindow(Session(), NameTable(str(tmp_path / "names.txt")), start=False)
    window.show_status("Loading...")
    window.show_devices([NAS])
    assert "names.txt" in window.names_warning.text()


def test_refresh_retries_a_failed_registration(window):
    class Unregistered(Session):
        attempts = 0

        def has_token(self):
            return False

        def register(self):
            self.attempts += 1
            raise FreeboxError("denied", "Authorization denied")

    window.session, window.tasks, errors = Unregistered(), Inline(), []
    window.show_error = errors.append
    window.connect_box()
    window.refresh()
    assert window.session.attempts == 2 and len(errors) == 2


def test_unreachable_box_on_device_info_uses_the_status_bar(window):
    class Down(Session):
        permissions = {"parental": True}

        def get(self, path):
            raise FreeboxError("unreachable", "Freebox: down")

    window.session, window.tasks, errors = Down(), Inline(), []
    window.show_error = errors.append
    window.show_devices([NAS])
    window.info_devices.selectRow(0)
    assert errors == [] and "down" in window.statusBar().currentMessage()


def test_vanished_device_does_not_hand_the_selection_to_another(window):
    window.show_devices([NAS, TV])
    window.device_list.selectRow(row_of(window, NAS))
    window.open_device_info()
    window.show_devices([TV])
    assert window.selected_id(window.device_list) is None
    assert window.selected_id(window.info_devices) is None
    assert window.info_attributes.rowCount() == 0
    assert not window.device_buttons["wol"].isEnabled()


def test_device_info_refresh_reads_the_box_again(window, monkeypatch):
    window.show_devices([NAS])
    window.info_devices.selectRow(0)
    renamed = Device(id=NAS.id, mac=NAS.mac, name="nas-renamed")
    monkeypatch.setattr("freeboxmonitor.api.devices.list_devices", lambda session: [renamed])
    window.tasks = Inline()
    window.device_buttons["refresh"].click()
    values = [window.info_attributes.item(r, 1).text() for r in range(window.info_attributes.rowCount())]
    assert "nas-renamed" in values
