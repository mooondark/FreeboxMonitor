import pytest

from freeboxmonitor.api import dhcp

CONFIG = dhcp.DhcpConfig(True, "192.168.1.10", "192.168.1.200", "192.168.1.254", "255.255.255.0", ["192.168.1.254"])
LEASE = dhcp.StaticLease("AA:BB:CC:00:00:01", "AA:BB:CC:00:00:01", "192.168.1.20")


class Session:
    def __init__(self):
        self.calls = []

    def __getattr__(self, method):
        return lambda *args: self.calls.append((method, *args))


@pytest.mark.parametrize("start,end", [("192.168.1.200", "192.168.1.10"), ("192.168.2.10", "192.168.2.20"), ("x", "192.168.1.20")])
def test_invalid_range_is_refused(start, end):
    assert dhcp.validate_config(dhcp.DhcpConfig(True, start, end, CONFIG.gateway, CONFIG.netmask, []))


def test_valid_config_is_accepted():
    assert dhcp.validate_config(CONFIG) == ""


def test_duplicate_ip_or_mac_is_refused_but_own_entry_can_change():
    assert dhcp.validate_lease("AA:BB:CC:00:00:02", "192.168.1.20", CONFIG, [LEASE])
    assert dhcp.validate_lease(LEASE.mac, "192.168.1.21", CONFIG, [LEASE])
    assert dhcp.validate_lease(LEASE.mac, "192.168.1.20", CONFIG, [LEASE], LEASE.id) == ""


@pytest.mark.parametrize("mac,ip", [("zz", "192.168.1.30"), ("AA:BB:CC:00:00:02", "300.1.1.1"),
                                    ("AA:BB:CC:00:00:02", "10.0.0.1"), ("AA:BB:CC:00:00:02", CONFIG.gateway)])
def test_bad_mac_or_ip_is_refused(mac, ip):
    assert dhcp.validate_lease(mac, ip, CONFIG, [])


def test_requests():
    s = Session()
    dhcp.add_lease(s, "aa:bb:cc:00:00:02", "192.168.1.30", "nas")
    dhcp.update_lease(s, "ID", "192.168.1.31", "x")
    dhcp.delete_lease(s, "ID")
    dhcp.save_config(s, CONFIG)
    assert s.calls == [
        ("post", "dhcp/static_lease/", {"mac": "AA:BB:CC:00:00:02", "ip": "192.168.1.30", "comment": "nas"}),
        ("put", "dhcp/static_lease/ID", {"ip": "192.168.1.31", "comment": "x"}),
        ("delete", "dhcp/static_lease/ID"),
        ("put", "dhcp/config/", {"enabled": True, "ip_range_start": "192.168.1.10",
                                 "ip_range_end": "192.168.1.200",
                                 "dns": ["192.168.1.254", "", "", "", ""]}),
    ]


def test_ipv6_dns_request_keeps_two_slots():
    s = Session()
    dhcp.save_ipv6_dns(s, True, ["2001:678:8::3"])
    assert s.calls == [("put", "dhcpv6/config/", {"use_custom_dns": True, "dns": ["2001:678:8::3", ""]})]


@pytest.mark.parametrize("custom,servers", [(True, ["", ""]), (True, ["192.168.1.1", ""]), (False, ["zz", ""])])
def test_bad_ipv6_dns_is_refused(custom, servers):
    assert dhcp.validate_config(dhcp.replace(CONFIG, dns6_custom=custom, dns6=servers))
