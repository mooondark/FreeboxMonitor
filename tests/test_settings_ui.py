import pytest
from PyQt6 import QtWidgets

from freeboxmonitor.api.session import FreeboxError
from freeboxmonitor.dlg.form import FormDialog
from freeboxmonitor.main_window import MainWindow
from test_ui import Inline, app  # noqa: F401 (app is a fixture)

REPLIES = {
    "dhcp/config/": {"enabled": True, "ip_range_start": "192.168.1.10", "ip_range_end": "192.168.1.200",
                     "gateway": "192.168.1.254", "netmask": "255.255.255.0", "dns": ["192.168.1.254", ""]},
    "dhcp/static_lease/": [{"id": "AA:BB:CC:00:00:01", "mac": "AA:BB:CC:00:00:01", "ip": "192.168.1.20",
                            "hostname": "nas"}],
    "dhcp/dynamic_lease/": [{"mac": "AA:BB:CC:00:00:02", "ip": "192.168.1.30", "hostname": "pc",
                             "lease_remaining": 3700}],
    "dhcpv6/config/": {"enabled": True, "use_custom_dns": True, "dns": ["2001:678:8::3", ""]},
    "fw/redir/": [{"id": 4, "enabled": True, "ip_proto": "tcp", "wan_port_start": 80, "wan_port_end": 80,
                   "lan_ip": "192.168.1.20", "lan_port": 8080, "src_ip": "0.0.0.0", "comment": "web"}],
}


class Box:
    permissions = {}

    def __init__(self):
        self.writes = []

    def has_token(self):
        return True

    def get(self, path):
        return REPLIES[path]

    def put(self, *args):
        self.writes.append(("put", *args))

    def post(self, *args):
        self.writes.append(("post", *args))

    def delete(self, *args):
        self.writes.append(("delete", *args))


@pytest.fixture
def window(app):
    w = MainWindow(Box(), start=False)
    w.tasks, w.errors = Inline(), []
    w.show_error = lambda e: w.errors.append(str(e))
    w.ask = lambda question: True
    return w


def fill_form(monkeypatch, *values):
    """Type the values in the next form and press OK; the dialog keeps its own validation."""
    def run(dialog):
        dialog.set_values(values)
        dialog.accept()
        return dialog.result()
    monkeypatch.setattr(FormDialog, "exec", run)


def column(table, col):
    return [table.item(r, col).text() for r in range(table.rowCount())]


def test_dhcp_tab_lists_leases(window):
    window.tabs.setCurrentWidget(window.dhcp_tab)
    assert column(window.dhcp_tab.static, 3) == ["192.168.1.20"]
    assert column(window.dhcp_tab.dynamic, 4) == ["1 h 01 min"]
    assert "192.168.1.10" in column(window.dhcp_tab.server, 2)


def test_invalid_lease_is_not_sent(window, monkeypatch):
    window.tabs.setCurrentWidget(window.dhcp_tab)
    fill_form(monkeypatch, "AA:BB:CC:00:00:09", "192.168.1.20", "")
    window.dhcp_tab.add_click()
    assert window.session.writes == []


def test_valid_lease_is_sent(window, monkeypatch):
    window.tabs.setCurrentWidget(window.dhcp_tab)
    fill_form(monkeypatch, "AA:BB:CC:00:00:09", "192.168.1.21", "x")
    window.dhcp_tab.add_click()
    assert window.session.writes[0][:2] == ("post", "dhcp/static_lease/")


def test_delete_asks_first(window):
    window.tabs.setCurrentWidget(window.dhcp_tab)
    window.dhcp_tab.static.selectRow(0)
    window.ask = lambda question: False
    window.dhcp_tab.delete_click()
    assert window.session.writes == []


def test_nat_tab_lists_rules_and_toggle_sends_the_opposite_state(window):
    window.tabs.setCurrentWidget(window.nat_tab)
    assert column(window.nat_tab.table, 3) == ["80"]
    window.nat_tab.table.selectRow(0)
    window.nat_tab.toggle_click()
    assert window.session.writes == [("put", "fw/redir/4", {"enabled": False})]


def test_import_of_a_bad_file_sends_nothing(window, tmp_path, monkeypatch):
    path = tmp_path / "rules.csv"
    path.write_text("bad;file\n")
    monkeypatch.setattr(QtWidgets.QFileDialog, "getOpenFileName", lambda *a: (str(path), ""))
    window.tabs.setCurrentWidget(window.nat_tab)
    window.nat_tab.import_click()
    assert window.session.writes == [] and window.errors


def test_refused_write_shows_the_box_message_and_rereads(window):
    window.tabs.setCurrentWidget(window.nat_tab)
    window.nat_tab.table.selectRow(0)

    def refuse(*args):
        raise FreeboxError("noent", "gone")
    window.session.delete = refuse
    window.nat_tab.delete_click()
    assert window.errors == ["gone"] and window.nat_tab.table.rowCount() == 1


def test_editing_the_port_of_a_single_port_rule_does_not_open_a_range(window, monkeypatch):
    window.tabs.setCurrentWidget(window.nat_tab)
    window.nat_tab.table.selectRow(0)

    def change_port(dialog):
        values = dialog.values()
        values[2] = "81"
        dialog.set_values(values)
        dialog.accept()
        return dialog.result()
    monkeypatch.setattr(FormDialog, "exec", change_port)
    window.nat_tab.edit_click()
    body = window.session.writes[0][2]
    assert (body["wan_port_start"], body["wan_port_end"]) == (81, 81)


def test_superscript_digit_in_a_port_is_refused_not_raised(window, monkeypatch):
    window.tabs.setCurrentWidget(window.nat_tab)
    fill_form(monkeypatch, True, "TCP", "80²", "", "192.168.1.20", "80", "", "")
    window.nat_tab.add_click()
    assert window.session.writes == []


def test_partial_import_tells_how_far_it_went(window, tmp_path, monkeypatch):
    path = tmp_path / "rules.csv"
    header = "enabled;proto;wan_start;wan_end;lan_ip;lan_port;src_ip;comment\n"
    path.write_text(header + "".join(f"True;tcp;{p};{p};192.168.1.20;{p};;\n" for p in (1, 2, 3)))
    monkeypatch.setattr(QtWidgets.QFileDialog, "getOpenFileName", lambda *a: (str(path), ""))

    def post(url, body):
        if body["wan_port_start"] == 2:
            raise FreeboxError("inval", "busy")
        window.session.writes.append(("post", url, body))
    window.tabs.setCurrentWidget(window.nat_tab)
    window.session.post = post
    window.nat_tab.import_click()
    assert len(window.session.writes) == 1
    assert "1/3" in window.errors[0] and "busy" in window.errors[0]


@pytest.mark.parametrize("tab", ["dhcp_tab", "nat_tab"])
def test_buttons_have_icons(window, tab):
    buttons = getattr(window, tab).findChildren(QtWidgets.QPushButton)
    assert buttons and all(not b.icon().isNull() for b in buttons)


def test_dhcp_setup_sends_ipv6_dns_only_when_changed(window, monkeypatch):
    window.tabs.setCurrentWidget(window.dhcp_tab)
    assert "2001:678:8::3" in column(window.dhcp_tab.server, 2)

    def press_ok(dialog):
        dialog.accept()
        return dialog.result()
    monkeypatch.setattr(FormDialog, "exec", press_ok)
    window.dhcp_tab.setup_click()
    assert [w[1] for w in window.session.writes] == ["dhcp/config/"]

    window.session.writes.clear()
    fill_form(monkeypatch, True, "192.168.1.10", "192.168.1.200", "192.168.1.254", "", "", "", "", True, "2a01:4f8:c013:29d::122", "")
    window.dhcp_tab.setup_click()
    assert window.session.writes[1] == ("put", "dhcpv6/config/",
                                        {"use_custom_dns": True, "dns": ["2a01:4f8:c013:29d::122", ""]})


def test_dhcp_setup_has_five_dns_fields_and_skips_gaps(window, monkeypatch):
    window.tabs.setCurrentWidget(window.dhcp_tab)
    fill_form(monkeypatch, True, "192.168.1.10", "192.168.1.200", "9.9.9.9", "", "1.1.1.1", "", "8.8.8.8",
              True, "2001:678:8::3", "")
    window.dhcp_tab.setup_click()
    assert window.session.writes[0][2]["dns"] == ["9.9.9.9", "1.1.1.1", "8.8.8.8", "", ""]
