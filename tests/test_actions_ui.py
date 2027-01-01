import pytest
from PyQt6 import QtWidgets

from freeboxmonitor.dlg.form import FormDialog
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
