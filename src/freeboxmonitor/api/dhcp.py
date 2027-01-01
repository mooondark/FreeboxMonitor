"""DHCP server and leases."""
import ipaddress
import re
from dataclasses import dataclass, field, replace  # noqa: F401 (replace is part of the module interface)

DNS_SLOTS = 5       # As in Freebox OS
MAC_RE = re.compile(r"^([0-9A-F]{2}:){5}[0-9A-F]{2}$")


@dataclass
class StaticLease:
    id: str
    mac: str
    ip: str
    comment: str = ""
    hostname: str = ""


@dataclass
class DynamicLease:
    mac: str
    ip: str
    hostname: str = ""
    remaining: int = 0
    static: bool = False


@dataclass
class DhcpConfig:
    enabled: bool
    start: str
    end: str
    gateway: str
    netmask: str
    dns: list = field(default_factory=list)
    dns6_custom: bool = False
    dns6: list = field(default_factory=list)    # Primary, secondary


def read(session):
    c = session.get("dhcp/config/")
    config = DhcpConfig(c.get("enabled", False), c.get("ip_range_start", ""), c.get("ip_range_end", ""),
                        c.get("gateway", ""), c.get("netmask", ""), [d for d in c.get("dns", []) if d])
    v6 = session.get("dhcpv6/config/")
    config.dns6_custom, config.dns6 = v6.get("use_custom_dns", False), _two(v6.get("dns", []))
    static = [StaticLease(s["id"], s.get("mac", "").upper(), s.get("ip", ""), s.get("comment", ""), s.get("hostname", ""))
              for s in session.get("dhcp/static_lease/") or []]
    dynamic = [DynamicLease(d.get("mac", "").upper(), d.get("ip", ""), d.get("hostname", ""),
                            d.get("lease_remaining", 0), d.get("is_static", False))
               for d in session.get("dhcp/dynamic_lease/") or []]
    return config, static, dynamic


def _two(servers):
    return (list(servers) + ["", ""])[:2]


def _address(text):
    try:
        return ipaddress.IPv4Address(text)
    except ValueError:
        return None


def _network(config):
    return ipaddress.IPv4Network(f"{config.gateway}/{config.netmask}", strict=False)


def validate_config(config):
    """Error message, empty when valid."""
    start, end = _address(config.start), _address(config.end)
    if start is None or end is None or any(_address(d) is None for d in config.dns):
        return "Invalid IP address."
    for server in filter(None, config.dns6):
        try:
            ipaddress.IPv6Address(server)
        except ValueError:
            return "Invalid IPv6 address."
    if config.dns6_custom and not any(config.dns6):
        return "Enter at least one IPv6 DNS server."
    if start not in _network(config) or end not in _network(config):
        return "The address is outside the local network."
    if start > end:
        return "The range start is after its end."
    return ""


def validate_lease(mac, ip, config, leases, lease_id=None):
    """Error message, empty when valid. lease_id is the entry being edited."""
    mac, address = mac.upper(), _address(ip)
    if not MAC_RE.match(mac):
        return "Invalid MAC address."
    if address is None:
        return "Invalid IP address."
    if address not in _network(config) or ip == config.gateway:
        return "The address is outside the local network."
    others = [lease for lease in leases if lease.id != lease_id]
    if any(lease.ip == ip for lease in others):
        return "This IP address already has a static lease."
    if any(lease.mac == mac for lease in others):
        return "This device already has a static lease."
    return ""


def add_lease(session, mac, ip, comment):
    session.post("dhcp/static_lease/", {"mac": mac.upper(), "ip": ip, "comment": comment})


def update_lease(session, lease_id, ip, comment):
    session.put(f"dhcp/static_lease/{lease_id}", {"ip": ip, "comment": comment})


def delete_lease(session, lease_id):
    session.delete(f"dhcp/static_lease/{lease_id}")


def save_config(session, config):
    session.put("dhcp/config/", {"enabled": config.enabled, "ip_range_start": config.start,
                                 "ip_range_end": config.end,
                                 "dns": (config.dns + [""] * DNS_SLOTS)[:DNS_SLOTS]})


def save_ipv6_dns(session, custom, servers):
    session.put("dhcpv6/config/", {"use_custom_dns": custom, "dns": _two(servers)})
