"""LAN devices: the only place that knows the Freebox JSON format."""
from dataclasses import dataclass, field

from freeboxmonitor.api.session import FreeboxError
from freeboxmonitor.app import LmTools

BANDS = {"2d4g": "2.4G", "5g": "5G", "6g": "6G", "60g": "60G"}
HOST_TYPES = ["workstation", "laptop", "smartphone", "tablet", "printer", "vg_console", "television", "nas",
              "ip_camera", "ip_phone", "freebox_player", "freebox_hd", "freebox_wifi", "networking_device",
              "multimedia_device", "thermostat", "outlet", "light", "appliances", "other"]
BLOCK_RULE_NAME = "FreeboxMonitor"


@dataclass
class Device:
    id: str
    mac: str = ""
    name: str = ""
    type: str = "other"
    vendor: str = ""
    active: bool = False
    reachable: bool = False
    ipv4: str = ""
    ipv4_reachable: bool = False
    reserved: bool = False
    ipv4_list: list = field(default_factory=list)   # (address, active, reachable)
    ipv6_list: list = field(default_factory=list)   # (address, active, reachable)
    ipv6_local: str = ""    # Last used link-local address
    link: str = ""
    repeater: str = ""      # Name of the repeater this device is
    wifi: bool = False
    signal: int = None
    rx: int = None          # Counters are seen from the device: rx is what it receives
    tx: int = None
    rx_rate: int = None
    tx_rate: int = None
    first_seen: int = None
    last_seen: int = None
    domain: str = ""
    names: list = field(default_factory=list)       # (name, source)
    details: list = field(default_factory=list)     # (label, value)


def parse_host(h, reserved_macs=(), repeaters=None):
    mac = h.get("l2ident", {}).get("id", "").upper()
    d = Device(id=h["id"], mac=mac, name=h.get("primary_name", ""), type=h.get("host_type") or "other",
               vendor=h.get("vendor_name", ""), active=h.get("active", False), reachable=h.get("reachable", False),
               reserved=mac in reserved_macs, repeater=(repeaters or {}).get(mac, ""), first_seen=h.get("first_activity"),
               last_seen=h.get("last_time_reachable"), domain=h.get("domain_name") or h.get("local_domain", ""),
               names=[(n.get("name", ""), n.get("source", "")) for n in h.get("names", [])])

    conns = h.get("l3connectivities", [])
    for af, target in (("ipv4", d.ipv4_list), ("ipv6", d.ipv6_list)):
        target.extend((c["addr"], c.get("active", False), c.get("reachable", False)) for c in conns if c.get("af") == af)
    ipv4 = [c for c in conns if c.get("af") == "ipv4"]
    if ipv4:
        best = max(ipv4, key=lambda c: (c.get("active", False), c.get("last_activity", 0)))
        d.ipv4, d.ipv4_reachable = best["addr"], best.get("reachable", False)

    local = [c for c in conns if c.get("af") == "ipv6" and c["addr"].lower().startswith("fe80")]
    if local:
        d.ipv6_local = max(local, key=lambda c: c.get("last_activity", 0))["addr"]

    for source, values in h.get("info", {}).items():
        d.details += [(f"{source.upper()} {k}", str(v)) for k, v in values.items()]

    ap = h.get("access_point")
    if ap and d.active:
        where = "Box" if ap.get("type") == "gateway" else (repeaters or {}).get(ap.get("mac", "").upper(), "Repeater")
        d.link = where
        if ap.get("connectivity_type") == "wifi":
            info = ap.get("wifi_information", {})
            d.wifi = True
            d.link = f"{where} - Wi-Fi {BANDS.get(info.get('band'), '')}".rstrip()
            d.signal = info.get("signal")
            # The access point counts from its side: what it sends is what the device receives
            d.rx, d.tx = ap.get("tx_bytes"), ap.get("rx_bytes")
            d.rx_rate, d.tx_rate = ap.get("tx_rate"), ap.get("rx_rate")
            d.details += [(label, str(info[key])) for label, key in (
                ("SSID", "ssid"), ("Standard", "standard"), ("PHY Rx (Mb/s x10)", "phy_tx_rate"),
                ("PHY Tx (Mb/s x10)", "phy_rx_rate")) if key in info]
        elif "ethernet_information" in ap:
            speed = ap["ethernet_information"].get("speed")
            if speed:
                d.details.append(("Link speed (Mb/s)", str(speed)))
    return d


def _optional(session, path):
    """A read which only completes the list: its failure must not freeze it."""
    try:
        return session.get(path)
    except FreeboxError as e:
        LmTools.error(path, e)
        return None


def list_devices(session):
    hosts = session.get("lan/browser/pub/") or []
    reserved = {lease.get("mac", "").upper() for lease in _optional(session, "dhcp/static_lease/") or []}
    repeaters = {}
    # Needed to recognise a repeater, with or without devices behind it
    if any(h.get("host_type") == "freebox_wifi" or (h.get("access_point") or {}).get("type") not in (None, "gateway")
           for h in hosts):
        repeaters = {r.get("main_mac", "").upper(): r.get("name", "Repeater") for r in _optional(session, "repeater/") or []}
    devices = [parse_host(h, reserved, repeaters) for h in hosts]
    _add_switch_ports(session, devices)
    return devices


def split_link(link):
    """("Box", "Wi-Fi 5G") from a link text; cut before "Wi-Fi", a repeater name may hold a hyphen."""
    where, wifi, band = link.partition(" - Wi-Fi")
    return where, "Wi-Fi" + band if wifi else ""


def port_name(port_id):
    return f"Port {'SFP+' if port_id == 9999 else port_id}"


def ports(session):
    """(name, up, speed, bytes received, bytes sent) of the box ports, counted from the box side as in Freebox OS."""
    result = []
    for port in sorted(session.get("switch/status/") or [], key=lambda p: p["id"]):
        up = port.get("link") == "up"
        stats = (_optional(session, f"switch/port/{port['id']}/stats/") or {}) if up else {}
        speed = str(port.get("speed", ""))
        if speed.isdecimal():
            speed = f"{int(speed) / 1000:g}G" if int(speed) >= 1000 else f"{speed}M"
        result.append((port_name(port["id"]), up, speed, stats.get("rx_good_bytes"), stats.get("tx_bytes")))
    return result


def _add_switch_ports(session, devices):
    """Wired devices: port number, and the port counters when the device is alone on it."""
    wired = {d.mac: d for d in devices if d.active and not d.wifi and d.link == "Box"}
    for port in _optional(session, "switch/status/") or []:
        macs = [m["mac"].upper() for m in port.get("mac_list", [])]
        if port.get("link") != "up" or not any(m in wired for m in macs):
            continue
        stats = _optional(session, f"switch/port/{port['id']}/stats/") if len(macs) == 1 else None
        for mac in macs:
            d = wired.get(mac)
            if d is None:
                continue
            d.link = port_name(port['id'])
            if stats:
                d.rx, d.tx = stats.get("tx_bytes"), stats.get("rx_good_bytes")
                d.rx_rate, d.tx_rate = stats.get("tx_bytes_rate"), stats.get("rx_bytes_rate")


def set_name(session, host_id, name):
    session.put(f"lan/browser/pub/{host_id}/", {"id": host_id, "primary_name": name})


def set_type(session, host_id, host_type):
    session.put(f"lan/browser/pub/{host_id}/", {"id": host_id, "host_type": host_type})


def wake(session, mac):
    session.post("lan/wol/pub/", {"mac": mac, "password": ""})


def forget(session, host_id):
    session.delete(f"lan/browser/pub/{host_id}/")


def _rules_for(session, mac):
    return [r for r in session.get("parental/filter/") or [] if mac in (m.upper() for m in r.get("macs", []))]


def is_blocked(session, mac):
    return any(r.get("filter_state") == "denied" for r in _rules_for(session, mac))


def set_blocked(session, mac, blocked):
    """Block or unblock through parental control, without ever touching a rule covering other devices."""
    rules = _rules_for(session, mac)
    if any(len(r.get("macs", [])) > 1 for r in rules):
        raise FreeboxError("shared_rule", "This device belongs to a parental control rule shared with other "
                                          "devices. Change it in Freebox OS.")
    body = {"forced": blocked, "forced_mode": "denied" if blocked else "allowed"}
    for rule in rules:
        session.put(f"parental/filter/{rule['id']}", body)
    if blocked and not rules:
        session.post("parental/filter/", {"macs": [mac], "desc": BLOCK_RULE_NAME, **body})
