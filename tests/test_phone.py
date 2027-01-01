import pytest

from freeboxmonitor.api import monitor, phone
from freeboxmonitor.api.devices import Device
from test_dhcp import Session


class Box(Session):
    def __init__(self, replies=None):
        super().__init__()
        self.replies = replies or {}

    def get(self, path):
        return self.replies.get(path)

    def post(self, path, body):
        self.calls.append(("post", path, body))
        return {"id": 12}


def test_call_log_writes():
    s = Box()
    phone.delete_call(s, 5)
    phone.delete_all_calls(s)
    phone.mark_all_read(s)
    assert s.calls == [("delete", "call/log/5"), ("post", "call/log/delete_all/", {}),
                       ("post", "call/log/mark_all_as_read/", {})]


def test_contacts_are_read_with_or_without_embedded_numbers():
    s = Box({"contact/?limit=-1": [{"id": 1, "display_name": "Ana", "numbers": [{"id": 3, "type": "mobile", "number": "06"}]},
                                   {"id": 2, "display_name": "Bo"}],
             "contact/2/numbers/": [{"id": 4, "type": "fixed", "number": "01"}]})
    ana, bo = phone.contacts(s)
    assert (ana.number("mobile"), bo.number("fixed"), bo.number("work")) == ("06", "01", "")
    assert phone.contacts(Box()) == []


def test_new_contact_then_its_numbers():
    s = Box()
    phone.save_contact(s, phone.Contact(None, first="Ana", last="Li"), {"mobile": "0600", "fixed": ""})
    assert s.calls == [
        ("post", "contact/", {"display_name": "Ana Li", "first_name": "Ana", "last_name": "Li", "company": ""}),
        ("post", "number/", {"contact_id": 12, "number": "0600", "type": "mobile"})]


def test_edit_changes_only_what_differs_and_leaves_other_numbers():
    s = Box()
    contact = phone.Contact(1, "Ana", numbers=[{"id": 3, "type": "mobile", "number": "06"},
                                               {"id": 4, "type": "fixed", "number": "01"},
                                               {"id": 5, "type": "fax", "number": "09"}])
    phone.save_contact(s, contact, {"mobile": "07", "fixed": "", "work": ""})
    assert s.calls[1:] == [("delete", "number/4"), ("put", "number/3", {"number": "07", "type": "mobile"})] or \
        s.calls[1:] == [("put", "number/3", {"number": "07", "type": "mobile"}), ("delete", "number/4")]


@pytest.mark.parametrize("name,number", [("", "0600"), ("Ana", "abc"), ("Ana", "1" * 40)])
def test_bad_contacts_are_refused(name, number):
    assert phone.validate(phone.Contact(None, first=name), {"mobile": number})


def test_csv_round_trip_and_bad_lines():
    contact = phone.Contact(1, "Ana; Li", "Ana", "Li", "", [{"id": 3, "type": "mobile", "number": "+33 6"}])
    (read, numbers), = phone.from_csv(phone.to_csv([contact]))
    assert (read.id, read.display, numbers["mobile"]) == (None, "Ana; Li", "+33 6")
    with pytest.raises(ValueError, match="2"):
        phone.from_csv(phone.to_csv([]) + ";;;;abc;;\n")
    with pytest.raises(ValueError, match="1"):
        phone.from_csv("nom\nAna\n")


def test_map_groups_by_access_point_then_link():
    devices = [Device(id="a", mac="a", name="a", active=True, link="Box · port 2"),
               Device(id="b", mac="b", name="b", active=True, link="Salon · Wi-Fi 5G"),
               Device(id="c", mac="c", name="c", active=True, link="Box"),
               Device(id="d", mac="d", name="d", active=False, link="")]
    tree = monitor.topology(devices)
    assert {ap: {k: [d.id for d in v] for k, v in links.items()} for ap, links in tree.items()} == {
        "Box": {"port 2": ["a"], "Unknown link": ["c"]}, "Salon": {"Wi-Fi 5G": ["b"]}}


def test_csv_keeps_leading_zero_and_plus_in_a_spreadsheet_and_defuses_formulas():
    contact = phone.Contact(1, "=1+1", numbers=[{"id": 1, "type": "mobile", "number": "0600"},
                                                {"id": 2, "type": "fixed", "number": "+33 1"}])
    text = phone.to_csv([contact])
    assert ";'0600;" in text and ";'+33 1;" in text and "\n'=1+1;" in text
    (read, numbers), = phone.from_csv(text)
    assert (read.display, numbers["mobile"], numbers["fixed"]) == ("=1+1", "0600", "+33 1")


def test_a_contact_created_without_its_numbers_is_reported_as_such():
    class Refusing(Box):
        def post(self, path, body):
            if path == "number/":
                raise RuntimeError("refused")
            return {"id": 12}
    with pytest.raises(phone.PartialContact):
        phone.save_contact(Refusing(), phone.Contact(None, "Ana"), {"mobile": "0600"})


def test_an_untouched_odd_number_does_not_block_an_edit():
    contact = phone.Contact(1, "Ana", numbers=[{"id": 3, "type": "mobile", "number": "06/07"}])
    assert phone.validate(contact, {"mobile": "06/07"}) == ""


def test_null_values_from_the_box_become_empty_texts():
    s = Box({"contact/?limit=-1": [{"id": 1, "display_name": None, "company": None,
                                   "numbers": [{"id": 3, "type": "mobile", "number": None}]}]})
    contact, = phone.contacts(s)
    assert (contact.name(), contact.company, contact.number("mobile")) == ("", "", "")
