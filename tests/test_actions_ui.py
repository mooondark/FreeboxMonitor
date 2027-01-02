import io

import pytest
import segno
from PyQt6 import QtWidgets

from freeboxmonitor.dlg.ddns import DdnsDialog
from freeboxmonitor.api import box
from freeboxmonitor.dlg.form import FormDialog
from freeboxmonitor.dlg.guests import GuestDialog, QrDialog
from freeboxmonitor.dlg.schedule import ScheduleDialog
from freeboxmonitor.main_window import MainWindow
from test_settings_ui import fill_form
from test_ui import Inline, app  # noqa: F401 (app is a fixture)

REPLIES = {"wifi/config/": {"enabled": True}, "fw/dmz/": {"enabled": False, "ip": ""},
           "connection/config/": {"ping": True}}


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


@pytest.fixture
def window(app):
    w = MainWindow(Box(), start=False)
    w.tasks, w.questions = Inline(), []
    w.answer = True
    w.ask = lambda question: w.questions.append(question) or w.answer
    w.errors = []
    w.show_error = lambda e: w.errors.append(str(e))
    return w


def test_opening_the_tab_writes_nothing(window):
    window.tabs.setCurrentWidget(window.actions_tab)
    assert window.session.writes == []


@pytest.mark.parametrize("click", ["wifi_toggle_click", "reboot_click", "ping_click"])
def test_refused_confirmation_writes_nothing(window, click):
    window.answer = False
    getattr(window.actions_tab, click)()
    assert window.questions and window.session.writes == []


def test_wifi_toggle_warns_and_sends_the_opposite_state(window):
    window.actions_tab.wifi_toggle_click()
    assert window.session.writes == [("put", "wifi/config/", {"enabled": False})]
    assert "connexion" in window.questions[0]


def test_dmz_form_sends_the_address(window, monkeypatch):
    fill_form(monkeypatch, True, "192.168.1.5")
    window.actions_tab.dmz_click()
    assert window.session.writes == [("put", "fw/dmz/", {"enabled": True, "ip": "192.168.1.5"})]


def test_schedule_grid_changes_only_the_selected_slots(window):
    dialog = ScheduleDialog(False, ["on"] * 336)
    dialog.grid.setRangeSelected(QtWidgets.QTableWidgetSelectionRange(1, 0, 1, 1), True)
    dialog.set_selection("off")
    mapping = dialog.mapping()
    assert mapping[48:50] == ["off", "off"] and mapping.count("off") == 2


def open_wifi(window, monkeypatch, *values):
    window.session.get = lambda path: [{"id": "AA", "use_shared_params": True,
                                        "shared_bss_params": {"ssid": " home ", "hide_ssid": False}}]
    fill_form(monkeypatch, *values)
    window.actions_tab.wifi_config_click()


def test_wifi_name_spaces_are_kept(window, monkeypatch):
    open_wifi(window, monkeypatch, " home ", "", "", True)
    assert window.session.writes == [("put", "wifi/bss/AA", {"config": {"ssid": " home ", "hide_ssid": True}})]


def test_wifi_key_typed_differently_twice_is_not_sent(window, monkeypatch):
    open_wifi(window, monkeypatch, " home ", "secretpass1", "secretpass2", False)
    assert window.session.writes == []


def test_wifi_unchanged_form_writes_nothing(window, monkeypatch):
    open_wifi(window, monkeypatch, " home ", "", "", False)
    assert window.session.writes == [] and window.questions == []


def test_very_long_brightness_is_refused_not_raised(window, monkeypatch):
    window.session.get = lambda path: {"brightness": 100}
    fill_form(monkeypatch, "9" * 5000, False, False)
    window.actions_tab.screen_click()
    assert window.session.writes == []


def test_confirmation_defaults_to_no(app, monkeypatch):
    seen = []
    monkeypatch.setattr(QtWidgets.QMessageBox, "question",
                        lambda *a: seen.append(a) or QtWidgets.QMessageBox.StandardButton.No)
    assert MainWindow(Box(), start=False).ask("?") is False
    assert seen[0][-1] == QtWidgets.QMessageBox.StandardButton.No


DDNS = {f"connection/ddns/{p}/": {"enabled": False, "user": "", "hostname": ""} for p in ("dyndns", "noip", "ovh")}


def fill_ddns(monkeypatch, **providers):
    """providers: name=(enabled, user, password, host), typed into the single dialog."""
    def fake_exec(dialog):
        for name, (enabled, user, password, host) in providers.items():
            fields = dialog.fields[name]
            fields[0].setChecked(enabled)
            for widget, value in zip(fields[1:], (user, password, host)):
                widget.setText(value)
        dialog.accept()
        return dialog.result()
    monkeypatch.setattr(DdnsDialog, "exec", fake_exec)


def test_one_dyndns_dialog_writes_only_the_changed_providers(window, monkeypatch):
    window.session.get = lambda path: DDNS[path]
    fill_ddns(monkeypatch, ovh=(True, "me", "secret", "me.ovh.net"))
    window.actions_tab.ddns_click()
    assert window.session.writes == [("put", "connection/ddns/ovh/", {"enabled": True, "user": "me",
                                                                     "password": "secret", "hostname": "me.ovh.net"})]
    assert "OVH" in window.questions[0] and "secret" not in window.questions[0]


def test_unchanged_dyndns_dialog_writes_and_asks_nothing(window, monkeypatch):
    window.session.get = lambda path: DDNS[path]
    fill_ddns(monkeypatch)
    window.actions_tab.ddns_click()
    assert window.session.writes == [] and window.questions == []


def test_enabling_dyndns_without_a_host_name_is_refused(window, monkeypatch):
    window.session.get = lambda path: DDNS[path]
    fill_ddns(monkeypatch, noip=(True, "me", "", ""))
    window.actions_tab.ddns_click()
    assert window.session.writes == []


def test_dyndns_passwords_are_masked(window):
    dialog = DdnsDialog({p: {} for p in ("dyndns", "noip", "ovh")})
    assert all(f[2].echoMode() == QtWidgets.QLineEdit.EchoMode.Password for f in dialog.fields.values())


GUEST = {"id": 1, "params": {"description": "Ami", "key": "12345678abc", "access_type": "net_only"}}
GUEST_NETWORK = {"ssid": "Maison-invité", "hide_ssid": False, "encryption": "wpa2_psk_ccmp"}


def guest_window(window, monkeypatch, keys=()):
    window.session.get = lambda path: {"wifi/custom_key/": list(keys), "wifi/custom_keys/config/": GUEST_NETWORK}[path]
    shown = []
    monkeypatch.setattr(QrDialog, "exec", lambda dialog: shown.append(dialog) or 0)
    return shown


def test_wifi_qr_text_escapes_what_would_end_a_field():
    assert box.wifi_qr("a;b", 'p\\w:d,"', False) == 'WIFI:T:WPA;S:a\\;b;P:p\\\\w\\:d\\,\\";;'
    assert box.wifi_qr("n", "k", True).endswith(";H:true;;")


def test_created_guest_access_shows_its_qr_code(window, monkeypatch):
    shown = guest_window(window, monkeypatch)

    def fake_exec(dialog):
        dialog.set_values(["Ami", "12345678abc", "24", "0", "Internet seulement"])
        return 1
    monkeypatch.setattr(FormDialog, "exec", fake_exec)
    window.actions_tab.add_guest(("Maison-invité", False))
    assert window.session.writes[0][1] == "wifi/custom_key/"
    assert [(d.ssid, d.text) for d in shown] == [("Maison-invité", "WIFI:T:WPA;S:Maison-invité;P:12345678abc;;")]


def test_refused_guest_access_shows_no_qr_code(window, monkeypatch):
    shown = guest_window(window, monkeypatch)

    def refuse(*a):
        raise RuntimeError("refused")
    window.session.post = refuse
    window.show_error = lambda e: None
    monkeypatch.setattr(FormDialog, "exec", lambda d: d.set_values(["Ami", "12345678abc", "24", "0",
                                                                    "Internet seulement"]) or 1)
    window.actions_tab.add_guest(("Maison", False))
    assert shown == []


def test_qr_column_shows_the_code_again_and_saves_a_png(window, monkeypatch, tmp_path):
    shown = guest_window(window, monkeypatch, [GUEST])
    monkeypatch.setattr(GuestDialog, "exec",
                        lambda d: d.table.cellWidget(0, 3).click() or 0)
    window.actions_tab.guests_click()
    assert shown[0].ssid == "Maison-invité", "guests join their own network, not the main one"
    utf8 = io.BytesIO()     # Phones read the accents of a network name as UTF-8 only
    segno.make(shown[0].text.encode(), error="m", micro=False).save(utf8, kind="png", scale=8, border=4)
    assert shown[0]._png == utf8.getvalue()
    path = tmp_path / "qr.png"
    asked = []
    monkeypatch.setattr(QtWidgets.QFileDialog, "getSaveFileName",
                        lambda *a: asked.append(a[2]) or (str(path), ""))
    shown[0].save()
    assert asked == ["wifi-Ami.png"] and path.read_bytes().startswith(b"\x89PNG")
    assert not shown[0].image.pixmap().isNull()
