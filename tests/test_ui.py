import os

os.environ["QT_QPA_PLATFORM"] = "offscreen"

import pytest
from PyQt6 import QtCore, QtWidgets

from freeboxmonitor.api.devices import Device
from freeboxmonitor.api.session import FreeboxError
from freeboxmonitor.app import LmConfig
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
def window(app):
    return MainWindow(Session(), start=False)


def text(window, row, col):
    item = window.device_list.item(row, col)
    return item.text() if item else ""


def row_of(window, device):
    return next(r for r in range(window.device_list.rowCount()) if text(window, r, Col.Key) == device.id)


def test_inactive_device_is_listed_with_empty_cells(window):
    window.show_devices([NAS, TV])
    row = row_of(window, TV)
    assert [text(window, row, c) for c in (Col.Name, Col.IP, Col.Link, Col.Rx)] == ["tv", "", "", ""]


def test_refresh_keeps_sort_and_selection_and_drops_vanished_devices(window):
    window.show_devices([NAS, TV])
    window.device_list.sortItems(Col.Name, QtCore.Qt.SortOrder.DescendingOrder)
    window.device_list.selectRow(row_of(window, NAS))
    other = Device(id="ether-3", mac="AA:BB:CC:00:00:03", name="zz")
    window.show_devices([other, NAS])
    assert [text(window, r, Col.Name) for r in range(window.device_list.rowCount())] == ["zz", "nas"]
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
    assert NAS.mac in values and "nas" in values
    assert not window.block_button.isEnabled()      # No parental control permission


class Inline:
    """Runs the box calls immediately, so tests see their outcome."""
    def run(self, work, on_success, on_error, write=False):
        try:
            result = work()
        except Exception as e:
            on_error(e)
        else:
            on_success(result)

    def stop(self):
        pass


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


def test_columns_are_resizable_and_name_fits_the_longest(window):
    header = window.device_list.horizontalHeader()
    assert all(header.sectionResizeMode(c) == QtWidgets.QHeaderView.ResizeMode.Interactive for c in Col if c)
    window.show_devices([NAS])
    short = window.device_list.columnWidth(Col.Name)
    long = Device(id="ether-9", name="a very long device name " * 4, ipv6_local="fe80::9")
    window.show_devices([NAS, long])
    assert window.device_list.columnWidth(Col.Name) > short
    assert text(window, row_of(window, long), Col.IPv6) == "fe80::9"


def test_refresh_keeps_a_width_chosen_by_hand(window):
    window.show_devices([NAS])
    window.device_list.setColumnWidth(Col.Name, 333)
    window.show_devices([NAS, TV])
    assert window.device_list.columnWidth(Col.Name) == 333


def test_text_columns_fit_their_longest_value_and_the_manufacturer_is_capped(window):
    w = window
    table = w.device_list
    short = Device(id="a", mac="AA", name="a", link="Port 1", vendor="Free")
    w.show_devices([short])
    widths = {c: table.columnWidth(c) for c in (Col.MAC, Col.IP, Col.IPv6, Col.Link, Col.Vendor)}
    long = Device(id="b", mac="AA:BB:CC:DD:EE:FF", name="b", ipv4="192.168.100.100",
                  ipv6_local="fe80::1234:5678:9abc:def0", link="Box - Wi-Fi 2.4G", vendor="x" * 32)
    w.show_devices([short, long])
    assert all(table.columnWidth(c) > widths[c] for c in widths)
    capped = table.columnWidth(Col.Vendor)
    longer = Device(id="c", mac="CC", name="c", vendor="x" * 90)
    w.show_devices([short, long, longer])
    assert table.columnWidth(Col.Vendor) == capped
    cell = table.item(row_of(w, longer), Col.Vendor)
    assert cell.text() == "x" * 90 and cell.toolTip() == "x" * 90
    assert Col.Vendor == Col.Link + 1


@pytest.mark.parametrize("maximized", [True, False])
def test_window_reopens_maximized_or_not_as_it_was_closed(app, tmp_path, monkeypatch, maximized):
    from freeboxmonitor.app import LmConfig
    monkeypatch.setattr(LmConfig, "CONFIG_DIR", str(tmp_path))
    monkeypatch.setattr(LmConfig, "CONFIG_FILE", str(tmp_path / "c.txt"))
    monkeypatch.setattr(LmConfig.LmConf, "Maximized", not maximized, raising=False)
    first = MainWindow(Session(), start=False)
    first.showMaximized() if maximized else first.show()
    first.close()
    LmConfig.LmConf.Maximized = not maximized
    LmConfig.LmConf.load()
    second = MainWindow(Session(), start=False)
    second.open()
    assert second.isMaximized() == maximized
    second.close()


def test_menu_groups_and_order(app, monkeypatch):
    from freeboxmonitor.app import lang
    monkeypatch.setattr(lang, "language", "FR")
    sidebar = MainWindow(Session(), start=False).sidebar
    menu = [(label.text(), [sidebar._tab_widget.tabText(sidebar._tab_widget.indexOf(box.itemAt(i).widget()._tab)) for i in range(box.count())])
            for label, box in zip(sidebar._group_labels, sidebar._group_boxes)]
    assert menu == [("", ["Tableau de bord"]),
                    ("Surveillance", ["Appareils", "Infos appareil", "Graphes", "Infos Freebox", "Évènements",
                                      "Téléphone"]),
                    ("Réseau", ["Carte", "DHCP", "NAT/PAT"]),
                    ("Équipements", ["Répéteurs"]),
                    ("", ["Actions"])]
