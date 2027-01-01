import logging
import sys
import threading
import time

import pytest
from PyQt6 import QtCore, QtWidgets

from freeboxmonitor import errors
from freeboxmonitor.api import devices, nat, sheet
from freeboxmonitor.api.session import FreeboxError
from freeboxmonitor.app.tasks import Tasks
from freeboxmonitor.dlg.LmExportTable import ExportTableDialog
from freeboxmonitor.main_window import MainWindow
from test_ui import Inline, app  # noqa: F401 (app is a fixture)


# 1. Unexpected errors
def test_unexpected_error_is_shown_and_logged_once_at_a_time(app, monkeypatch, caplog):
    shown = []

    def critical(*args):
        shown.append(args[-1])
        sys.excepthook(KeyError, KeyError("again"), None)     # Raised while the box is open

    monkeypatch.setattr(QtWidgets.QMessageBox, "critical", critical)
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    errors.install()
    with caplog.at_level(logging.ERROR):
        sys.excepthook(KeyError, KeyError("boom"), None)
    assert len(shown) == 1 and "boom" in shown[0] and "boom" in caplog.text and "again" in caplog.text


# 2. Exports
@pytest.mark.parametrize("value,written", [("=1+1", "'=1+1"), ("+33 1", "'+33 1"), ("-1+2", "'-1+2"), ("@x", "'@x"),
                                           ("-52 dBm", "-52 dBm"), ("nas", "nas"), ("", "")])
def test_guard_only_defuses_what_a_spreadsheet_would_read_as_a_formula(value, written):
    assert sheet.guard(value) == written and sheet.unguard(written) == value


def test_table_export_defuses_names_and_writes_any_character(app, tmp_path, monkeypatch):
    table = QtWidgets.QTableWidget(1, 1)
    table.setHorizontalHeaderLabels(["Name"])
    table.setItem(0, 0, QtWidgets.QTableWidgetItem("=cmd 📱"))
    path = tmp_path / "t.csv"
    monkeypatch.setattr(QtWidgets.QFileDialog, "getSaveFileName", lambda *a: (str(path), ""))

    class App:
        class _task:
            start = end = staticmethod(lambda *a: None)
    ExportTableDialog(table, App()).do_export_table()
    assert path.read_bytes().startswith(b"\xef\xbb\xbf") and "'=cmd 📱" in path.read_text(encoding="utf-8-sig")


def test_redirection_comment_is_defused_and_read_back():
    rule = nat.Redirection(None, True, "tcp", 80, 80, "192.168.1.2", 80, comment="=1+1")
    assert ";'=1+1\n" in nat.to_csv([rule])
    assert nat.from_csv(nat.to_csv([rule]))[0].comment == "=1+1"


# 3. Revoked token
class Revoked:
    permissions = {}
    registered = 0

    def has_token(self):
        return True

    def get(self, path):
        if not self.registered:
            raise FreeboxError("invalid_token", "revoked")
        return []

    def register(self, waiting=None):
        self.registered += 1


@pytest.mark.parametrize("answer", [True, False])
def test_revoked_token_offers_a_new_authorization(app, answer):
    window = MainWindow(Revoked(), start=False)
    window.tasks, questions = Inline(), []
    window.ask = lambda q: questions.append(q) or answer
    window.refresh()
    assert len(questions) == 1 and window.session.registered == int(answer)


def test_a_display_error_does_not_stop_the_automatic_refresh(app):
    window = MainWindow(Revoked(), start=False)
    window.tasks, window._auto_refresh = Inline(), True
    window.session.registered = 1
    window.show_devices = lambda devices: 1 / 0
    with pytest.raises(ZeroDivisionError):
        window.refresh()
    assert window._timer.isActive()


# 4. Closing
def test_closing_drops_queued_reads_but_sends_queued_writes(app):
    tasks, gate, done = Tasks(), threading.Event(), []
    nothing = lambda *a: None
    tasks.run(gate.wait, nothing, nothing)
    tasks.run(lambda: done.append("read"), nothing, nothing)
    tasks.run(lambda: done.append("write"), nothing, nothing, write=True)
    tasks.stop()
    gate.set()
    for _ in range(100):
        if done:
            break
        time.sleep(0.02)
    time.sleep(0.1)
    assert done == ["write"]


# 5. Secondary reads
@pytest.mark.parametrize("broken", ["dhcp/static_lease/", "switch/status/", "repeater/", "switch/port/1/stats/"])
def test_device_list_survives_a_failing_secondary_read(broken):
    replies = {"lan/browser/pub/": [{"id": "a", "active": True, "l2ident": {"id": "aa"},
                                     "access_point": {"type": "gateway", "connectivity_type": "ethernet"}},
                                    {"id": "b", "active": True, "l2ident": {"id": "bb"},
                                     "access_point": {"type": "repeater", "mac": "cc"}}],
               "dhcp/static_lease/": [], "repeater/": [],
               "switch/status/": [{"id": 1, "link": "up", "mac_list": [{"mac": "aa"}]}], "switch/port/1/stats/": {}}

    class Box:
        def get(self, path):
            if path == broken:
                raise FreeboxError("x", "refused")
            return replies[path]
    assert [d.id for d in devices.list_devices(Box())] == ["a", "b"]
