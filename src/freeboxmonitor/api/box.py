"""Box wide settings: Wi-Fi, network options, screen and reboot."""
import ipaddress

from freeboxmonitor.api.devices import BANDS

DDNS_PROVIDERS = ["dyndns", "noip", "ovh"]


class PartialWrite(Exception):
    def __init__(self, done, total, cause):
        super().__init__(str(cause))
        self.done, self.total = done, total


def wifi_enabled(session):
    return session.get("wifi/config/").get("enabled", False)


def wifi_status(session):
    """(name, active) for each band of the box, then for the guest access."""
    enabled = wifi_enabled(session)
    bands = {}
    for ap in session.get("wifi/ap/") or []:        # A band with two radios is active if one of them is
        band = ap.get("config", {}).get("band")
        bands[band] = bands.get(band, False) or (enabled and ap.get("status", {}).get("state") == "active")
    order = ("2d4g", "5g", "6g", "60g")
    return [(f"{BANDS.get(b, b)}Hz", bands[b]) for b in sorted(bands, key=lambda b: order.index(b) if b in order else 9)] \
        + [("Guest", enabled and bool(guests(session)))]


def set_wifi(session, enabled):
    session.put("wifi/config/", {"enabled": enabled})


def wifi_network(session):
    """(ids of the networks sharing the common settings, name, hidden)."""
    shared = [b for b in session.get("wifi/bss/") or [] if b.get("use_shared_params")]
    if not shared:
        return [], "", False
    params = shared[0].get("shared_bss_params", {})
    return [b["id"] for b in shared], params.get("ssid", ""), params.get("hide_ssid", False)


def validate_wifi(ssid, key):
    if not 1 <= len(ssid.encode()) <= 32:
        return "The network name must have 1 to 32 characters."
    if key and not (8 <= len(key) <= 63 and key.isascii() and key.isprintable()):
        return "The key must have 8 to 63 characters, without accents."
    return ""


def save_wifi_network(session, bss_ids, ssid, key, hidden):
    config = {"ssid": ssid, "hide_ssid": hidden, **({"key": key} if key else {})}
    failures = []
    for bss_id in bss_ids:      # Every band is tried: a half changed network is the worst outcome
        try:
            session.put(f"wifi/bss/{bss_id}", {"config": config})
        except Exception as e:
            failures.append(e)
    if failures:
        raise PartialWrite(len(bss_ids) - len(failures), len(bss_ids), failures[0])


def wifi_qr(ssid, key, hidden):
    """The text which phones read in a Wi-Fi QR code."""
    ssid, key = ("".join("\\" + c if c in '\\;,:"' else c for c in text) for text in (ssid, key))
    return f"WIFI:T:WPA;S:{ssid};P:{key};{'H:true;' if hidden else ''};"


def guest_network(session):
    """(name, hidden) of the network the guest keys open: not the main one."""
    config = session.get("wifi/custom_keys/config/")     # Not documented, read from Freebox OS
    return config.get("ssid", ""), bool(config.get("hide_ssid"))


def schedule(session):
    planning = session.get("wifi/planning/")
    return planning.get("use_planning", False), planning.get("mapping", [])


def save_schedule(session, enabled, mapping):
    session.put("wifi/planning/", {"use_planning": enabled, "mapping": mapping})


def guests(session):
    return session.get("wifi/custom_key/") or []


def add_guest(session, description, key, duration, max_use, access):
    session.post("wifi/custom_key/", {"description": description, "key": key, "duration": duration,
                                      "max_use_count": max_use, "access_type": access})


def delete_guest(session, key_id):
    session.delete(f"wifi/custom_key/{key_id}")


def dmz(session):
    d = session.get("fw/dmz/")
    return d.get("enabled", False), d.get("ip", "")


def validate_dmz(enabled, ip):
    if not enabled and not ip:
        return ""
    try:
        address = ipaddress.IPv4Address(ip)
    except ValueError:
        return "Invalid IP address."
    if not address.is_private or address.is_unspecified:
        return "The address is outside the local network."
    return ""


def set_dmz(session, enabled, ip):
    session.put("fw/dmz/", {"enabled": enabled, "ip": ip})


def ping_enabled(session):
    return session.get("connection/config/").get("ping", False)


def set_ping(session, enabled):
    session.put("connection/config/", {"ping": enabled})


def ddns(session, provider):
    return session.get(f"connection/ddns/{provider}/")


def save_ddns(session, provider, enabled, user, password, hostname):
    body = {"enabled": enabled, "user": user, "hostname": hostname, **({"password": password} if password else {})}
    session.put(f"connection/ddns/{provider}/", body)


def lcd(session):
    return session.get("lcd/config/")


def set_lcd(session, brightness, hide_led, hide_key):
    session.put("lcd/config/", {"brightness": brightness, "hide_status_led": hide_led, "hide_wifi_key": hide_key})


def reboot(session):
    session.post("system/reboot/", {})
