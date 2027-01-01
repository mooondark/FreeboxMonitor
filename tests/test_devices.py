import pytest

from freeboxmonitor.api import devices
from freeboxmonitor.api.session import FreeboxError

PC = "AA:BB:CC:00:00:01"
PHONE = "AA:BB:CC:00:00:02"


def host(mac, **extra):
    return {"id": f"ether-{mac.lower()}", "primary_name": "pc", "host_type": "laptop", "active": True,
            "reachable": True, "l2ident": {"id": mac, "type": "mac_address"}, **extra}


WIFI = host(PHONE, access_point={"type": "gateway", "connectivity_type": "wifi", "mac": "F0:00:00:00:00:01",
                                 "rx_bytes": 10, "tx_bytes": 20, "rx_rate": 1, "tx_rate": 2,
                                 "wifi_information": {"band": "5g", "signal": -55, "ssid": "home"}})
WIRED = host(PC, access_point={"type": "gateway", "connectivity_type": "ethernet", "rx_bytes": 900, "tx_bytes": 900},
             l3connectivities=[{"af": "ipv4", "addr": "192.168.1.9", "active": False, "reachable": False, "last_activity": 1},
                               {"af": "ipv4", "addr": "192.168.1.10", "active": True, "reachable": True, "last_activity": 2},
                               {"af": "ipv6", "addr": "fe80::1", "active": True, "reachable": True}])


def test_inactive_host_without_ip_or_access_point_has_empty_fields():
    d = devices.parse_host(host(PC, active=False, reachable=False))
    assert (d.ipv4, d.link, d.signal, d.rx, d.rx_rate, d.active) == ("", "", None, None, None, False)


def test_wifi_counters_are_seen_from_the_device():
    d = devices.parse_host(WIFI)
    assert (d.link, d.signal) == ("Box · Wi-Fi 5G", -55)
    assert (d.rx, d.tx, d.rx_rate, d.tx_rate) == (20, 10, 2, 1)


def test_active_ipv4_wins_and_static_lease_is_reserved():
    d = devices.parse_host(WIRED, reserved_macs={PC})
    assert (d.ipv4, d.ipv4_reachable, d.reserved) == ("192.168.1.10", True, True)


class FakeSession:
    def __init__(self, replies):
        self.replies, self.calls = replies, []

    def get(self, path):
        return self.replies[path]

    def put(self, path, body):
        self.calls.append(("PUT", path, body))

    def post(self, path, body):
        self.calls.append(("POST", path, body))

    def delete(self, path):
        self.calls.append(("DELETE", path, None))


def listing(mac_list):
    return FakeSession({
        "lan/browser/pub/": [WIRED],
        "dhcp/static_lease/": [],
        "switch/status/": [{"id": 2, "link": "up", "mac_list": mac_list}],
        "switch/port/2/stats/": {"tx_bytes": 500, "rx_good_bytes": 100, "tx_bytes_rate": 50, "rx_bytes_rate": 10},
    })


def test_wired_device_alone_on_its_port_gets_the_port_counters():
    d = devices.list_devices(listing([{"mac": PC}]))[0]
    assert (d.link, d.rx, d.tx, d.rx_rate, d.tx_rate) == ("Box · port 2", 500, 100, 50, 10)


def test_wired_device_sharing_its_port_has_no_counters():
    d = devices.list_devices(listing([{"mac": PC}, {"mac": PHONE}]))[0]
    assert (d.link, d.rx, d.rx_rate) == ("Box · port 2", None, None)


def rules(*macs_per_rule):
    return FakeSession({"parental/filter/": [
        {"id": i, "macs": list(macs), "filter_state": "allowed"} for i, macs in enumerate(macs_per_rule, 1)]})


def test_block_creates_a_rule_for_a_device_without_one():
    session = rules([PHONE])
    devices.set_blocked(session, PC, True)
    assert session.calls == [("POST", "parental/filter/",
                              {"macs": [PC], "desc": "FreeboxMonitor", "forced": True, "forced_mode": "denied"})]


def test_block_reuses_the_device_own_rule():
    session = rules([PC])
    devices.set_blocked(session, PC, True)
    assert session.calls == [("PUT", "parental/filter/1", {"forced": True, "forced_mode": "denied"})]


@pytest.mark.parametrize("blocked", [True, False])
def test_a_rule_shared_with_other_devices_is_never_changed(blocked):
    session = rules([PC, PHONE])
    with pytest.raises(FreeboxError) as error:
        devices.set_blocked(session, PC, blocked)
    assert error.value.code == "shared_rule" and session.calls == []


def test_rename_type_wake_forget_requests():
    session = FakeSession({})
    devices.set_name(session, "ether-x", "nas")
    devices.set_type(session, "ether-x", "nas")
    devices.wake(session, PC)
    devices.forget(session, "ether-x")
    assert session.calls == [
        ("PUT", "lan/browser/pub/ether-x/", {"id": "ether-x", "primary_name": "nas"}),
        ("PUT", "lan/browser/pub/ether-x/", {"id": "ether-x", "host_type": "nas"}),
        ("POST", "lan/wol/pub/", {"mac": PC, "password": ""}),
        ("DELETE", "lan/browser/pub/ether-x/", None),
    ]


def test_port_9999_is_named_sfp():
    session = listing([{"mac": PC}])
    session.replies["switch/status/"] = [{"id": 9999, "link": "up", "mac_list": [{"mac": PC}, {"mac": PHONE}]}]
    assert devices.list_devices(session)[0].link == "Box · port SFP+"


def test_ipv6_local_is_the_last_used_link_local_address():
    d = devices.parse_host(host(PC, l3connectivities=[
        {"af": "ipv6", "addr": "fe80::1", "last_activity": 10},
        {"af": "ipv6", "addr": "fe80::2", "last_activity": 30},
        {"af": "ipv6", "addr": "2a01:e0a::5", "last_activity": 50}]))
    assert d.ipv6_local == "fe80::2"
