import re

from freeboxmonitor import __version__
from freeboxmonitor.main_window import MainWindow
from test_ui import app  # noqa: F401 (app is a fixture)
from test_phone_ui import Box


def test_window_title_shows_the_version(app):
    assert re.fullmatch(r"\d+\.\d\d", __version__)
    assert MainWindow(Box(), start=False).windowTitle() == f"Freebox Monitor {__version__}"
