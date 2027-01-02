import argparse
import locale
import sys

from PyQt6 import QtWidgets

from freeboxmonitor import errors
from freeboxmonitor.api.session import FreeboxSession
from freeboxmonitor.app import LmConfig, lang


def main():
    parser = argparse.ArgumentParser(description="Freebox Monitor")
    parser.add_argument("--lang", choices=["fr", "en"], help="interface language (default: system)")
    args = parser.parse_args()
    errors.log_to_file()
    system = (locale.getlocale()[0] or "").lower()
    lang.language = (args.lang or ("fr" if system.startswith(("fr", "french")) else "en")).upper()

    app = QtWidgets.QApplication(sys.argv[:1])
    errors.install()
    LmConfig.LmConf.load()
    LmConfig.set_application_style()
    from freeboxmonitor.main_window import MainWindow
    window = MainWindow(FreeboxSession())
    window.open()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
