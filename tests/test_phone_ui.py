import pytest
from PyQt6 import QtWidgets

from freeboxmonitor.api import phone
from freeboxmonitor.api.devices import Device
from freeboxmonitor.main_window import MainWindow
from test_settings_ui import fill_form
from test_ui import Inline, app  # noqa: F401 (app is a fixture)

REPLIES = {
    "call/log/": [{"id": 5, "type": "missed", "datetime": 1_800_000_000, "number": "0102", "name": "Ana",
                   "duration": 0, "new": True}],
    "contact/?limit=-1": [{"id": 1, "display_name": "Ana", "first_name": "Ana",
                           "numbers": [{"id": 3, "type": "mobile", "number": "0600"}]}],
    "repeater/": [{"id": 1, "name": "Salon", "model": "r3", "connection": "connected", "firmware_version": "2.9"}],
}


class Box:
    permissions = {}

    def __init__(self):
        self.writes = []

    def has_token(self):
        return True

    def get(self, path):
        return REPLIES[path]

    def post(self, *args):
        self.writes.append(("post", *args))
        return {"id": 9}

    def put(self, *args):
        self.writes.append(("put", *args))

    def delete(self, path):
        self.writes.append(("delete", path))


@pytest.fixture
def window(app):
    w = MainWindow(Box(), start=False)
    w.tasks, w.questions, w.errors = Inline(), [], []
    w.answer = True
    w.ask = lambda q: w.questions.append(q) or w.answer
    w.show_error = lambda e: w.errors.append(str(e))
    return w


def open_phone(window):
    window.tabs.setCurrentWidget(window.phone_tab)
    return window.phone_tab


def test_opening_the_phone_tab_lists_and_writes_nothing(window):
    tab = open_phone(window)
    assert tab.calls.rowCount() == 1 and tab.contacts.rowCount() == 1 and window.session.writes == []


@pytest.mark.parametrize("click", ["delete_call_click", "delete_all_calls_click", "delete_contact_click",
                                   "delete_all_contacts_click"])
def test_refused_deletion_writes_nothing(window, click):
    tab = open_phone(window)
    tab.calls.selectRow(0)
    tab.contacts.selectRow(0)
    window.answer = False
    getattr(tab, click)()
    assert window.questions and window.session.writes == []


def test_deletion_without_selection_does_nothing(window):
    tab = open_phone(window)
    tab.delete_call_click()
    tab.delete_contact_click()
    assert window.questions == [] and window.session.writes == []


def test_confirmed_deletions_target_the_selected_entry(window):
    tab = open_phone(window)
    tab.calls.selectRow(0)
    tab.delete_call_click()
    tab.contacts.selectRow(0)
    tab.delete_contact_click()
    assert window.session.writes == [("delete", "call/log/5"), ("delete", "contact/1")]


def test_edit_form_keeps_what_is_not_changed(window, monkeypatch):
    tab = open_phone(window)
    tab.contacts.selectRow(0)
    fill_form(monkeypatch, "Ana", "Li", "", "Ana", "", "0700", "")
    tab.edit_contact_click()
    assert ("put", "number/3", {"number": "0700", "type": "mobile"}) in window.session.writes


def test_export_writes_the_contacts(window, tmp_path, monkeypatch):
    tab = open_phone(window)
    path = tmp_path / "c.csv"
    monkeypatch.setattr(QtWidgets.QFileDialog, "getSaveFileName", lambda *a: (str(path), ""))
    tab.export_click()
    assert "0600" in path.read_text(encoding="utf-8-sig")


def test_repeater_tab_follows_the_devices(window):
    window.show_devices([Device(id="a", mac="a", name="tv", active=True, link="Salon - Wi-Fi 5G"),
                         Device(id="b", mac="b", name="nas", active=True, link="Port 2")])
    window.tabs.setCurrentWidget(window.repeater_tab)
    table = window.repeater_tab.devices
    assert [table.item(r, 1).text() for r in range(table.rowCount())] == ["tv"]


@pytest.mark.parametrize("ip,shown", [({}, ""), ({"v4": "192.168.1.9", "v6": ["fe80::1"]}, "192.168.1.9"),
                                      ("192.168.1.9", "192.168.1.9"), (None, "")])
def test_repeater_address_in_any_shape(window, ip, shown):
    window.repeater_tab.show_data([{"id": 1, "name": "Salon", "ip": ip}])
    assert window.repeater_tab.table.item(0, 5).text() == shown


def import_file(window, tmp_path, monkeypatch, *names):
    tab = open_phone(window)
    path = tmp_path / "c.csv"
    path.write_text(phone.to_csv([phone.Contact(None, n) for n in names]), encoding="utf-8")
    monkeypatch.setattr(QtWidgets.QFileDialog, "getOpenFileName", lambda *a: (str(path), ""))
    tab.import_click()


def test_import_skips_the_contacts_already_there(window, tmp_path, monkeypatch):
    import_file(window, tmp_path, monkeypatch, "Ana", "Bo")
    assert [w[2]["display_name"] for w in window.session.writes] == ["Bo"] and "1" in window.questions[0]


def test_delete_all_says_what_the_export_does_not_keep(window):
    window.answer = False
    open_phone(window).delete_all_contacts_click()
    assert "exporté" in window.questions[0]


def test_export_without_contacts_does_not_overwrite_a_file(window, monkeypatch):
    monkeypatch.setattr(QtWidgets.QFileDialog, "getSaveFileName", lambda *a: pytest.fail("asked for a file"))
    open_phone(window).entries = []
    window.phone_tab.export_click()


def test_null_in_a_call_does_not_crash(window):
    window.phone_tab.show_data(([{"id": 1, "type": None, "datetime": None, "name": None, "number": None,
                                  "duration": None}], []))
    assert window.phone_tab.calls.rowCount() == 1


@pytest.mark.parametrize("ringing,path", [(False, "phone/fxs_ring_start/"), (True, "phone/fxs_ring_stop/")])
def test_ring_button_starts_or_stops_according_to_the_phone(window, ringing, path):
    tab = open_phone(window)
    window.session.get = lambda p: {"phone/": [{"type": "fxs", "is_ringing": ringing}], "contact/?limit=-1": [],
                                    "call/log/": []}[p]
    tab.ring_click()
    assert window.session.writes == [("post", path, {})] and len(window.questions) == 1


def test_ring_refused_sends_nothing(window):
    tab = open_phone(window)
    window.session.get = lambda p: [{"type": "fxs", "is_ringing": False}]
    window.answer = False
    tab.ring_click()
    assert window.session.writes == []


def test_contact_created_without_its_number_says_so_without_a_counter(window, monkeypatch):
    tab = open_phone(window)
    monkeypatch.setattr(tab, "form", lambda *a: ["Ana", "", "", "", "", "0600000000", ""])

    def post(path, body):
        if path == "number/":
            raise RuntimeError("refused")
        return {"id": 7}
    window.session.post = post
    errors = []
    window.show_error = lambda e: errors.append(str(e))
    tab.add_contact_click()
    assert "Ana" in errors[0] and "refused" in errors[0] and "0/1" not in errors[0]
