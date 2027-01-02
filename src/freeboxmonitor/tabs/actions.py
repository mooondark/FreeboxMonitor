"""Actions tab: box wide settings, read when asked and confirmed before being written."""
from PyQt6 import QtWidgets

from freeboxmonitor.api import box as api
from freeboxmonitor.app import LmConfig
from freeboxmonitor.app.lang import lx, mx
from freeboxmonitor.dlg.ddns import PROVIDERS, DdnsDialog
from freeboxmonitor.dlg.form import Password, Raw
from freeboxmonitor.dlg.guests import GuestDialog, QrDialog, params
from freeboxmonitor.dlg.schedule import ScheduleDialog
from freeboxmonitor.tabs.settings import SettingsTab

TAB_NAME = "actionsTab"
MAY_DISCONNECT = "You may lose your connection."
ACCESS = {"full": "Full access", "net_only": "Internet only"}


class ActionsTab(SettingsTab):
    def __init__(self, window):
        super().__init__(window, TAB_NAME)
        layout = QtWidgets.QHBoxLayout(self)
        layout.setSpacing(20)
        for title, buttons in (
                ("Wi-Fi", (("Enable / Disable", "enableWifi", self.wifi_toggle_click),
                           ("Configuration...", "wifiConfig", self.wifi_config_click),
                           ("Guest access...", "wifiGuestConfig", self.guests_click),
                           ("Scheduler...", "schedulerConfig", self.schedule_click))),
                ("Network", (("DMZ...", "dmz", self.dmz_click), ("DynDNS...", "dynDNS", self.ddns_click),
                             ("Ping response...", "pingResponse", self.ping_click))),
                ("Freebox", (("LEDs and Screen...", "screen", self.screen_click),
                             ("Reboot Freebox...", "rebootLivebox", self.reboot_click))),
                ("Application", (("Quit Application", "quit", window.close),))):
            group = QtWidgets.QGroupBox(lx(title))
            column = QtWidgets.QVBoxLayout(group)
            column.setSpacing(12)
            for label, name, action in buttons:
                button = QtWidgets.QPushButton(lx(label), objectName=name)
                button.clicked.connect(lambda _, a=action: a())
                column.addWidget(button)
            column.addStretch(1)
            layout.addWidget(group, 1)
        for group in self.findChildren(QtWidgets.QGroupBox):
            LmConfig.set_tooltips(group, TAB_NAME)

    def load(self):
        pass    # Nothing is displayed: each action reads what it needs

    # Plumbing
    def read_then(self, read, then):
        self.window_.tasks.run(lambda: read(self.window_.session), then, self.window_.show_error)

    def send(self, work):
        self.window_.tasks.run(lambda: work(self.window_.session),
                               lambda _: self.window_.show_status(mx("Done.")), self.window_.show_error,
                               write=True)

    def confirm(self, question, *args, risky=False):
        text = mx(question).format(*args)
        return self.window_.ask(f"{text}\n{mx(MAY_DISCONNECT)}" if risky else text)

    # Wi-Fi
    def wifi_toggle_click(self):
        def ask(enabled):
            question = "Turn the Wi-Fi off?" if enabled else "Turn the Wi-Fi on?"
            if self.confirm(question, risky=enabled):
                self.send(lambda s: api.set_wifi(s, not enabled))
        self.read_then(api.wifi_enabled, ask)

    def wifi_config_click(self):
        def edit(network):
            ids, ssid, hidden = network
            if not ids:
                self.window_.show_error(mx("No network uses the common settings. Change them in Freebox OS."))
                return
            values = self.form("Wi-Fi configuration", [
                ("Network name", Raw(ssid)), ("New key (empty: unchanged)", Password()),
                ("Repeat the new key", Password()), ("Hidden network", hidden)],
                lambda v: api.validate_wifi(v[0], v[1]) or ("" if v[1] == v[2] else "The two keys are different."))
            if not values or values == [ssid, "", "", hidden]:
                return      # Writing restarts the Wi-Fi, even without any change
            name, key, _, hide = values
            if self.confirm("Change the Wi-Fi settings?", risky=True):
                self.send(lambda s: self.save_network(s, ids, name, key, hide))
        self.read_then(api.wifi_network, edit)

    @staticmethod
    def save_network(session, ids, name, key, hidden):
        try:
            api.save_wifi_network(session, ids, name, key, hidden)
        except api.PartialWrite as e:
            raise RuntimeError(mx("Only {} of {} bands were changed. Check the Wi-Fi in Freebox OS. ({})").format(
                e.done, e.total, e)) from e

    def guests_click(self):
        def show(result):
            keys, network = result
            GuestDialog(keys, lambda: self.add_guest(network), self.delete_guest,
                        lambda entry: self.show_qr(network, params(entry).get("description", ""),
                                                   params(entry).get("key", "")), self).exec()
        self.read_then(lambda s: (api.guests(s), api.guest_network(s)), show)

    def show_qr(self, network, guest, key):
        ssid, hidden = network
        QrDialog(ssid, hidden, guest, key, self).exec()

    def add_guest(self, network):
        labels = {lx(label): value for value, label in ACCESS.items()}

        def check(v):
            if not v[0]:
                return "Enter a name."
            if api.validate_wifi("guest", v[1]) or not v[1]:
                return "The key must have 8 to 63 characters, without accents."
            return "" if all(n.isdecimal() and len(n) <= 5 for n in v[2:4]) else "Enter numbers."
        values = self.form("Add a guest access", [
            ("Name", ""), ("Key", ""), ("Duration (hours, 0: unlimited)", "24"),
            ("Devices (0: unlimited)", "0"), ("Access", lx(ACCESS["net_only"]), list(labels))], check)
        if values:
            name, key, hours, devices, access = values
            def created(_):
                self.window_.show_status(mx("Done."))
                self.show_qr(network, name, key)
            self.window_.tasks.run(
                lambda: api.add_guest(self.window_.session, name, key, int(hours) * 3600, int(devices), labels[access]),
                created, self.window_.show_error, write=True)

    def delete_guest(self, entry):
        name = params(entry).get("description", "")
        if self.confirm("Delete the guest access {}?", name):
            self.send(lambda s: api.delete_guest(s, entry["id"]))

    def schedule_click(self):
        def edit(current):
            enabled, mapping = current
            if not mapping or len(mapping) % 7:
                self.window_.show_error(mx("The Freebox sent no usable schedule."))
                return
            dialog = ScheduleDialog(enabled, mapping, self)
            if dialog.exec() and self.confirm("Save the Wi-Fi schedule?", risky=dialog.enabled()):
                self.send(lambda s: api.save_schedule(s, dialog.enabled(), dialog.mapping()))
        self.read_then(api.schedule, edit)

    # Network
    def dmz_click(self):
        def edit(current):
            values = self.form("DMZ...", [("Enabled", current[0]), ("IP", current[1])],
                               lambda v: api.validate_dmz(*v))
            question = "Expose {} to the whole Internet (DMZ)?" if values and values[0] else "Disable the DMZ?"
            if values and self.confirm(question, *values[1:]):
                self.send(lambda s: api.set_dmz(s, *values))
        self.read_then(api.dmz, edit)

    def ddns_click(self):
        def edit(current):
            dialog = DdnsDialog(current, self)
            if not dialog.exec():
                return
            changes = dialog.changes()
            names = ", ".join(PROVIDERS[p] for p in changes)
            if changes and self.confirm("Change the DynDNS settings ({})?", names):
                self.send(lambda s: self.save_ddns(s, changes))
        self.read_then(lambda s: {p: api.ddns(s, p) for p in api.DDNS_PROVIDERS}, edit)

    @staticmethod
    def save_ddns(session, changes):
        for provider, values in changes.items():
            try:
                api.save_ddns(session, provider, *values)
            except Exception as e:
                raise RuntimeError(f"{PROVIDERS[provider]} : {e}") from e

    def ping_click(self):
        def ask(enabled):
            question = "Stop answering pings from the Internet?" if enabled else "Answer pings from the Internet?"
            if self.confirm(question):
                self.send(lambda s: api.set_ping(s, not enabled))
        self.read_then(api.ping_enabled, ask)

    # Box
    def screen_click(self):
        def edit(current):
            values = self.form("LEDs and Screen...", [
                ("Brightness (0-100)", current.get("brightness", 100)),
                ("Hide the status LED", current.get("hide_status_led", False)),
                ("Hide the Wi-Fi key", current.get("hide_wifi_key", False))],
                lambda v: "" if v[0].isdecimal() and len(v[0]) <= 3 and int(v[0]) <= 100 else "The brightness goes from 0 to 100.")
            if values and self.confirm("Change the screen settings?"):
                self.send(lambda s: api.set_lcd(s, int(values[0]), values[1], values[2]))
        self.read_then(api.lcd, edit)

    def reboot_click(self):
        if self.confirm("Reboot the Freebox? Internet, phone and TV will stop for a few minutes.", risky=True):
            self.send(api.reboot)
