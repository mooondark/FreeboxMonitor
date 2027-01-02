"""NAT/PAT tab: port redirections."""
from PyQt6 import QtWidgets

from freeboxmonitor.api import nat as api
from freeboxmonitor.app.lang import lx, mx
from freeboxmonitor.tabs.common import item, selected_id
from freeboxmonitor.tabs.dhcp import ip_item
from freeboxmonitor.tabs.settings import SettingsTab

TAB_NAME = "natPatTab"


def _number(text):
    return int(text) if text.isdecimal() else 0


class NatTab(SettingsTab):
    def __init__(self, window):
        super().__init__(window, TAB_NAME)
        self.rules = []
        self.table = self.make_table([("Enabled", 70), ("Protocol", 90), ("External port", 110),
                                      ("Range end", 100), ("Internal IP", 130), ("Internal port", 110),
                                      ("Source IP", 130), ("Name", 200), ("Comment", 200)])
        box = QtWidgets.QVBoxLayout(self)
        box.addWidget(self.table, 1)
        box.addLayout(self.button_bar((
            ("Refresh", "refreshPat", self.load), ("Enable / Disable", "enablePat", self.toggle_click),
            ("Add...", "addPat", self.add_click), ("Edit...", "editPat", self.edit_click),
            ("Delete", "deletePat", self.delete_click), ("Export...", "exportPat", self.export_click),
            ("Import...", "importPat", self.import_click))))
        self.decorate()

    def read(self):
        return api.read(self.window_.session)

    def show_data(self, rules):
        self.rules = rules
        self.fill(self.table, [[r.id, lx("Yes") if r.enabled else lx("No"), r.proto.upper(),
                                item(str(r.wan_start), r.wan_start), item(str(r.wan_end), r.wan_end),
                                ip_item(r.lan_ip), item(str(r.lan_port), r.lan_port), r.src_ip or lx("All"),
                                r.hostname, r.comment] for r in rules])

    def selected_rule(self):
        rule_id = selected_id(self.table)
        return next((r for r in self.rules if str(r.id) == rule_id), None)

    def edit_rule(self, title, rule):
        def build(v):
            return api.replace(rule, enabled=v[0], proto=v[1].lower(), wan_start=_number(v[2]),
                               wan_end=_number(v[3] or v[2]), lan_ip=v[4], lan_port=_number(v[5]),
                               src_ip=v[6], comment=v[7])
        values = self.form(title, [
            ("Enabled", rule.enabled), ("Protocol", rule.proto.upper(), ["TCP", "UDP"]),
            ("External port", rule.wan_start or ""), ("Range end", rule.wan_end if rule.wan_end != rule.wan_start else ""),
            ("Internal IP", rule.lan_ip), ("Internal port", rule.lan_port or ""),
            ("Source IP", rule.src_ip), ("Comment", rule.comment)], lambda v: api.validate(build(v)))
        if values:
            self.write(lambda: api.save(self.window_.session, build(values)))

    def add_click(self):
        self.edit_rule("Add a redirection", api.Redirection(None, True, "tcp", 0, 0, "", 0))

    def edit_click(self):
        rule = self.selected_rule()
        if rule:
            self.edit_rule("Edit a redirection", rule)

    def describe(self, rule):
        return f"{rule.proto.upper()} {rule.wan_start} → {rule.lan_ip}:{rule.lan_port}"

    def toggle_click(self):
        rule = self.selected_rule()
        if rule is None:
            return
        question = "Disable the redirection {}?" if rule.enabled else "Enable the redirection {}?"
        if self.window_.ask(mx(question).format(self.describe(rule))):
            self.write(lambda: api.set_enabled(self.window_.session, rule.id, not rule.enabled))

    def delete_click(self):
        rule = self.selected_rule()
        if rule and self.window_.ask(mx("Delete the redirection {}?").format(self.describe(rule))):
            self.write(lambda: api.delete(self.window_.session, rule.id))

    def export_click(self):
        path = QtWidgets.QFileDialog.getSaveFileName(self, lx("Save File"), "redirections.csv", "*.csv")[0]
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8-sig", newline="") as f:      # BOM: read as UTF-8 by Excel
                f.write(api.to_csv(self.rules))
        except OSError as e:
            self.window_.show_error(e)

    def import_click(self):
        path = QtWidgets.QFileDialog.getOpenFileName(self, lx("Select file to import"), "", "*.csv")[0]
        if not path:
            return
        try:
            with open(path, encoding="utf-8-sig", newline="") as f:
                rules = api.from_csv(f.read())
        except (OSError, ValueError) as e:
            self.window_.show_error(e)
            return
        if rules and self.window_.ask(mx("Add {} redirections?").format(len(rules))):
            def work():
                for added, rule in enumerate(rules):
                    try:
                        api.save(self.window_.session, rule)
                    except Exception as e:
                        raise RuntimeError(mx("{}/{} redirections added, stopped at {}: {}").format(
                            added, len(rules), self.describe(rule), e)) from e
            self.write(work)
