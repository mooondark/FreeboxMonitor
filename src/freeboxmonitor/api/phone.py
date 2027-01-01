"""Call log and contacts."""
import csv
import io
import re
from dataclasses import dataclass, field

TYPES = ["fixed", "mobile", "work"]      # The other number types of a contact are left untouched
CSV_COLUMNS = ["display_name", "first_name", "last_name", "company", *TYPES]
NUMBER = re.compile(r"\+?[0-9 .\-()#*]{1,30}")


@dataclass
class Contact:
    id: int
    display: str = ""
    first: str = ""
    last: str = ""
    company: str = ""
    numbers: list = field(default_factory=list)      # [{id, type, number}]

    def number(self, type_):
        return next((n.get("number", "") for n in self.numbers if n.get("type") == type_), "")

    def name(self):
        return self.display or f"{self.first} {self.last}".strip() or self.company


def calls(session):
    return session.get("call/log/") or []


def delete_call(session, call_id):
    session.delete(f"call/log/{call_id}")


def delete_all_calls(session):
    session.post("call/log/delete_all/", {})


def mark_all_read(session):
    session.post("call/log/mark_all_as_read/", {})


def contacts(session):
    result = []
    for c in session.get("contact/?limit=-1") or []:
        numbers = c["numbers"] if "numbers" in c else session.get(f"contact/{c['id']}/numbers/")
        result.append(Contact(c["id"], c.get("display_name", ""), c.get("first_name", ""), c.get("last_name", ""),
                              c.get("company", ""), numbers or []))
    return result


def validate(contact, numbers):
    if not contact.name():
        return "Enter a name or a company."
    if any(n and not NUMBER.fullmatch(n) for n in numbers.values()):
        return "Invalid phone number."
    return ""


def save_contact(session, contact, numbers):
    """Create or update the contact, then only the numbers which differ."""
    body = {"display_name": contact.name(), "first_name": contact.first, "last_name": contact.last,
            "company": contact.company}
    if contact.id is None:
        contact_id = session.post("contact/", body)["id"]
    else:
        contact_id = contact.id
        session.put(f"contact/{contact_id}", body)
    for type_ in TYPES:
        old = next((n for n in contact.numbers if n.get("type") == type_), None)
        new = numbers.get(type_, "")
        if old and not new:
            session.delete(f"number/{old['id']}")
        elif old and new != old.get("number"):
            session.put(f"number/{old['id']}", {"number": new, "type": type_})
        elif new and not old:
            session.post("number/", {"contact_id": contact_id, "number": new, "type": type_})


def delete_contact(session, contact_id):
    session.delete(f"contact/{contact_id}")


def to_csv(entries):
    output = io.StringIO()
    writer = csv.writer(output, delimiter=";", lineterminator="\n")
    writer.writerow(CSV_COLUMNS)
    writer.writerows([c.name(), c.first, c.last, c.company, *(c.number(t) for t in TYPES)] for c in entries)
    return output.getvalue()


def from_csv(text):
    """[(contact, numbers)], all lines or none: ValueError names the first bad line."""
    rows = list(csv.reader(io.StringIO(text), delimiter=";"))
    if not rows or rows[0] != CSV_COLUMNS:
        raise ValueError(f"1: expected the columns {';'.join(CSV_COLUMNS)}")
    result = []
    for line, row in enumerate(rows[1:], 2):
        if not row:
            continue
        if len(row) != len(CSV_COLUMNS):
            raise ValueError(f"{line}: {len(CSV_COLUMNS)} columns expected")
        contact = Contact(None, *row[:4])
        numbers = dict(zip(TYPES, row[4:]))
        if error := validate(contact, numbers):
            raise ValueError(f"{line}: {error}")
        result.append((contact, numbers))
    return result
