import pytest
from PyQt6 import QtWidgets

from freeboxmonitor.app import LmConfig, lang
from test_ui import app  # noqa: F401 (fixture)


@pytest.mark.parametrize("language,yes,cancel", [("FR", "Oui", "Annuler"), ("EN", "Yes", "Cancel")])
def test_dialog_buttons_follow_the_interface_language(app, monkeypatch, language, yes, cancel):
    monkeypatch.setattr(lang, "language", language)
    LmConfig.translate_qt()
    box = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Yes
                                     | QtWidgets.QDialogButtonBox.StandardButton.Cancel)
    assert sorted(b.text().replace("&", "") for b in box.buttons()) == sorted([yes, cancel])
