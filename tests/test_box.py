import pytest

from freeboxmonitor.api import box
from test_dhcp import Session


def test_requests():
    s = Session()
    box.set_wifi(s, False)
    box.set_ping(s, True)
    box.set_dmz(s, True, "192.168.1.5")
    box.set_lcd(s, 50, True, False)
    box.save_schedule(s, True, ["on"] * 336)
    box.add_guest(s, "ami", "secretpass", 3600, 2, "net_only")
    box.delete_guest(s, 7)
    box.reboot(s)
    assert s.calls == [
        ("put", "wifi/config/", {"enabled": False}),
        ("put", "connection/config/", {"ping": True}),
        ("put", "fw/dmz/", {"enabled": True, "ip": "192.168.1.5"}),
        ("put", "lcd/config/", {"brightness": 50, "hide_status_led": True, "hide_wifi_key": False}),
        ("put", "wifi/planning/", {"use_planning": True, "mapping": ["on"] * 336}),
        ("post", "wifi/custom_key/", {"description": "ami", "key": "secretpass", "duration": 3600,
                                      "max_use_count": 2, "access_type": "net_only"}),
        ("delete", "wifi/custom_key/7"),
        ("post", "system/reboot/", {}),
    ]


def test_passwords_left_empty_are_not_sent():
    s = Session()
    box.save_wifi_network(s, ["AA", "BB"], "home", "", False)
    box.save_ddns(s, "ovh", True, "me", "", "me.ovh.net")
    assert s.calls == [
        ("put", "wifi/bss/AA", {"config": {"ssid": "home", "hide_ssid": False}}),
        ("put", "wifi/bss/BB", {"config": {"ssid": "home", "hide_ssid": False}}),
        ("put", "connection/ddns/ovh/", {"enabled": True, "user": "me", "hostname": "me.ovh.net"}),
    ]


def test_only_shared_networks_are_listed_for_the_common_settings():
    def bss(id_, shared):
        return {"id": id_, "use_shared_params": shared, "shared_bss_params": {"ssid": "home", "hide_ssid": False},
                "config": {"ssid": "home" if shared else "other", "hide_ssid": False}}

    class Box:
        def get(self, path):
            return [bss("AA", True), bss("BB", False), bss("CC", True)]
    assert box.wifi_network(Box()) == (["AA", "CC"], "home", False)


@pytest.mark.parametrize("ssid,key", [("", ""), ("x" * 33, ""), ("home", "short"), ("home", "x" * 64)])
def test_bad_wifi_values_are_refused(ssid, key):
    assert box.validate_wifi(ssid, key)


@pytest.mark.parametrize("enabled,ip", [(True, ""), (True, "nas"), (False, "zz")])
def test_bad_dmz_is_refused(enabled, ip):
    assert box.validate_dmz(enabled, ip)


def test_partial_wifi_write_tries_every_band_and_says_how_many_changed():
    class Flaky(Session):
        def put(self, path, body):
            if path.endswith("BB"):
                raise RuntimeError("unreachable")
            self.calls.append(path)

    s = Flaky()
    with pytest.raises(box.PartialWrite) as error:
        box.save_wifi_network(s, ["AA", "BB", "CC"], "home", "", False)
    assert s.calls == ["wifi/bss/AA", "wifi/bss/CC"] and (error.value.done, error.value.total) == (2, 3)


def test_wifi_key_must_be_printable_ascii():
    assert box.validate_wifi("home", "clé-secrète")


@pytest.mark.parametrize("ip", ["0.0.0.0", "8.8.8.8"])
def test_dmz_needs_a_local_address(ip):
    assert box.validate_dmz(True, ip)
