"""The three DynDNS providers in one window, as in Freebox OS."""
from PyQt6 import QtWidgets

from freeboxmonitor.app.lang import lx
from freeboxmonitor.dlg.device import button_box

PROVIDERS = {"dyndns": "DynDNS", "noip": "No-IP", "ovh": "OVH"}


class DdnsDialog(QtWidgets.QDialog):
    def __init__(self, current, parent=None):
        """current: {provider: settings sent by the box}."""
        super().__init__(parent)
        self.setWindowTitle(lx("DynDNS"))
        self.fields, self._initial = {}, {}
        box = QtWidgets.QVBoxLayout(self)
        for provider, settings in current.items():
            group = QtWidgets.QGroupBox(PROVIDERS[provider])
            form = QtWidgets.QFormLayout(group)
            enabled = QtWidgets.QCheckBox()
            enabled.setChecked(bool(settings.get("enabled")))
            user, host = (QtWidgets.QLineEdit(settings.get(k) or "") for k in ("user", "hostname"))
            password = QtWidgets.QLineEdit()      # Never filled: the box does not give it back
            password.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
            user.setMinimumWidth(280)
            for label, widget in (("Enabled", enabled), ("User", user), ("Password (empty: unchanged)", password),
                                  ("Host name", host)):
                form.addRow(lx(label), widget)
            self.fields[provider] = (enabled, user, password, host)
            self._initial[provider] = self.values(provider)
            box.addWidget(group)
        self._error = QtWidgets.QLabel()
        box.addWidget(self._error)
        box.addWidget(button_box(self))

    def values(self, provider):
        enabled, user, password, host = self.fields[provider]
        return enabled.isChecked(), user.text().strip(), password.text(), host.text().strip()

    def changes(self):
        """Only what the user modified, disabled providers first."""
        changed = {p: self.values(p) for p in self.fields if self.values(p) != self._initial[p]}
        return dict(sorted(changed.items(), key=lambda entry: entry[1][0]))

    def accept(self):
        for provider, (enabled, user, _, host) in self.changes().items():
            if enabled and not (user and host):
                self._error.setText(f"{PROVIDERS[provider]} : {lx('Enter the user and the host name.')}")
                return
        super().accept()
