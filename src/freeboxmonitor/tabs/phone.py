"""Phone tab: call log and contacts."""
import time

from PyQt6 import QtWidgets

from freeboxmonitor.api import phone as api
from freeboxmonitor.app.lang import lx, mx
from freeboxmonitor.tabs.common import item, selected_id
from freeboxmonitor.tabs.settings import SettingsTab

TAB_NAME = "phoneTab"
CALL_TYPES = {"missed": "Missed", "accepted": "Incoming", "outgoing": "Outgoing"}


class PhoneTab(SettingsTab):
    def __init__(self, window):
        super().__init__(window, TAB_NAME)
        self.entries = []
        box = QtWidgets.QVBoxLayout(self)

        self.calls = self.make_table([("Date", 160), ("Call type", 100), ("Name", 220), ("Number", 150),
                                      ("Duration", 90), ("New call", 70)])
        box.addWidget(QtWidgets.QLabel(lx("Call log")))
        box.addWidget(self.calls, 1)
        box.addLayout(self.button_bar((
            ("Refresh", "refreshCall", self.load), ("Ring the phone...", "phoneRing", self.ring_click),
            ("Mark all as read", "readAllCalls", self.read_all_click),
            ("Delete", "deleteCall", self.delete_call_click),
            ("Delete All...", "deleteAllCalls", self.delete_all_calls_click))))

        self.contacts = self.make_table([("Name", 240), ("Company", 180), ("Landline", 150), ("Mobile", 150),
                                         ("Work", 150)])
        self.contacts.doubleClicked.connect(lambda _: self.edit_contact_click())
        box.addWidget(QtWidgets.QLabel(lx("Contacts")))
        box.addWidget(self.contacts, 1)
        box.addLayout(self.button_bar((
            ("Add...", "addContact", self.add_contact_click), ("Edit...", "editContact", self.edit_contact_click),
            ("Delete", "deleteContact", self.delete_contact_click),
            ("Delete All...", "deleteAllContacts", self.delete_all_contacts_click),
            ("Export...", "exportContacts", self.export_click),
            ("Import...", "importContacts", self.import_click))))
        self.decorate()

    def read(self):
        return api.calls(self.window_.session), api.contacts(self.window_.session)

    def show_data(self, data):
        calls, self.entries = data
        self.fill(self.calls, [[c["id"], item(time.strftime("%d/%m/%Y %H:%M", time.localtime(c.get("datetime") or 0)),
                                              c.get("datetime") or 0),
                                lx(CALL_TYPES.get(c.get("type"), c.get("type") or "")), c.get("name") or "",
                                c.get("number") or "", item("{}:{:02d}".format(*divmod(c.get("duration") or 0, 60))
                                                     if c.get("duration") else "", c.get("duration") or 0),
                                lx("Yes") if c.get("new") else ""] for c in calls])
        self.fill(self.contacts, [[c.id, c.name(), c.company, *(c.number(t) for t in api.TYPES)]
                                  for c in self.entries])

    def ring_click(self):
        def ask(ringing):
            question = "Stop the phone ringing?" if ringing else "Make the home phone ring?"
            if self.window_.ask(mx(question)):
                self.write(lambda: api.ring(self.window_.session, not ringing))
        self.window_.tasks.run(lambda: api.is_ringing(self.window_.session), ask, self.window_.show_error)

    # Call log
    def read_all_click(self):
        if self.window_.ask(mx("Mark all calls as read?")):
            self.write(lambda: api.mark_all_read(self.window_.session))

    def delete_call_click(self):
        call_id = selected_id(self.calls)
        if call_id and self.window_.ask(mx("Delete this call? This cannot be undone.")):
            self.write(lambda: api.delete_call(self.window_.session, int(call_id)))

    def delete_all_calls_click(self):
        if self.calls.rowCount() and self.window_.ask(mx("Delete the whole call log? This cannot be undone.")):
            self.write(lambda: api.delete_all_calls(self.window_.session))

    # Contacts
    def selected_contact(self):
        contact_id = selected_id(self.contacts)
        return next((c for c in self.entries if str(c.id) == contact_id), None)

    def edit_contact(self, title, contact):
        def build(v):
            return (api.Contact(contact.id, v[3], v[0], v[1], v[2], contact.numbers),
                    dict(zip(api.TYPES, v[4:])))
        values = self.form(title, [
            ("First name", contact.first), ("Last name", contact.last), ("Company", contact.company),
            ("Displayed name", contact.display), ("Landline", contact.number("fixed")),
            ("Mobile", contact.number("mobile")), ("Work", contact.number("work"))],
            lambda v: api.validate(*build(v)))
        if values:
            def work():
                try:
                    api.save_contact(self.window_.session, *build(values))
                except api.PartialContact as e:
                    raise RuntimeError(mx("{} was created without all its numbers, check it ({}/{} done): {}")
                                       .format(build(values)[0].name(), 0, 1, e)) from e
            self.write(work)

    def add_contact_click(self):
        self.edit_contact("Add a contact", api.Contact(None))

    def edit_contact_click(self):
        contact = self.selected_contact()
        if contact:
            self.edit_contact("Edit a contact", contact)

    def delete_contact_click(self):
        contact = self.selected_contact()
        if contact and self.window_.ask(mx("Delete the contact {}? This cannot be undone.").format(contact.name())):
            self.write(lambda: api.delete_contact(self.window_.session, contact.id))

    def delete_all_contacts_click(self):
        entries = list(self.entries)
        if not entries or not self.window_.ask(
                mx("Delete all {} contacts? This cannot be undone.").format(len(entries)) + "\n"
                + mx("The export keeps only names, company and one landline, mobile and work number.")):
            return

        def work():
            for done, contact in enumerate(entries):
                try:
                    api.delete_contact(self.window_.session, contact.id)
                except Exception as e:
                    raise RuntimeError(mx("{}/{} contacts deleted, then: {}").format(done, len(entries), e)) from e
        self.write(work)

    def export_click(self):
        if not self.entries:
            return      # An empty file could replace a good backup
        path = QtWidgets.QFileDialog.getSaveFileName(self, lx("Save File"), "contacts.csv", "*.csv")[0]
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8-sig", newline="") as f:      # BOM: read as UTF-8 by Excel
                f.write(api.to_csv(self.entries))
        except OSError as e:
            self.window_.show_error(e)

    def import_click(self):
        path = QtWidgets.QFileDialog.getOpenFileName(self, lx("Select file to import"), "", "*.csv")[0]
        if not path:
            return
        try:
            with open(path, encoding="utf-8-sig", newline="") as f:
                entries = api.from_csv(f.read())
        except (OSError, ValueError) as e:
            self.window_.show_error(e)
            return
        known = {c.name().casefold() for c in self.entries}
        new = [(c, n) for c, n in entries if c.name().casefold() not in known]
        skipped, entries = len(entries) - len(new), new
        question = mx("Add {} contacts?").format(len(entries))
        if skipped:
            question += "\n" + mx("{} already present (same name), not imported.").format(skipped)
        if not entries:
            self.window_.show_status(mx("{} already present (same name), not imported.").format(skipped))
        elif self.window_.ask(question):
            def work():
                for done, (contact, numbers) in enumerate(entries):
                    try:
                        api.save_contact(self.window_.session, contact, numbers)
                    except api.PartialContact as e:
                        raise RuntimeError(mx("{} was created without all its numbers, check it ({}/{} done): {}")
                                           .format(contact.name(), done, len(entries), e)) from e
                    except Exception as e:
                        raise RuntimeError(mx("{}/{} contacts added, stopped at {}: {}").format(
                            done, len(entries), contact.name(), e)) from e
            self.write(work)
