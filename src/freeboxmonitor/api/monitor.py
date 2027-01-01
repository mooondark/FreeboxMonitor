"""Read-only supervision data: Internet, history, calls, and events deduced from the device list."""
import time
from dataclasses import dataclass


@dataclass
class Event:
    time: float
    device_id: str
    name: str
    kind: str
    detail: str = ""


def diff(old, devices, now):
    """Events between two readings; `old` is {id: Device}, None for the first reading."""
    if old is None:
        return []
    events = []
    for d in devices:
        before = old.get(d.id)
        if before is None:
            kind, detail = "New device", d.link
        elif d.active != before.active:
            kind, detail = ("Connected", d.link) if d.active else ("Disconnected", before.link)
        elif d.active and d.link and before.link and d.link != before.link and not _same_link(before.link, d.link):
            kind, detail = "Link changed", f"{before.link} → {d.link}"
        else:
            continue
        events.append(Event(now, d.id, d.name or d.mac, kind, detail))
    return events


def _same_link(a, b):
    """The port of a wired device is not always known: "Box" and "Port 2" are the same link."""
    return (a == "Box" and b.startswith("Port ")) or (b == "Box" and a.startswith("Port "))


def new_devices(devices, now, days=7):
    recent = [d for d in devices if d.first_seen and d.first_seen >= now - days * 86400]
    return sorted(recent, key=lambda d: d.first_seen, reverse=True)


def top_active(devices, count=5):
    """Wi-Fi devices only: wired rates are rarely known."""
    busy = [d for d in devices if d.active and d.wifi and (d.rx_rate or 0) + (d.tx_rate or 0) > 0]
    return sorted(busy, key=lambda d: (d.rx_rate or 0) + (d.tx_rate or 0), reverse=True)[:count]


def internet(session):
    connection = session.get("connection/")
    try:
        fibre = session.get("connection/ftth/")
    except Exception:       # Not a fibre line: only this part is missing
        fibre = {}
    return connection, fibre


def history(session, db, seconds, now=None):
    now = int(now or time.time())
    reply = session.post("rrd/", {"db": db, "date_start": now - seconds, "date_end": now})
    return reply.get("data") or []


def series(db, points):
    """{label: (times, values)} ready to draw."""
    if not points:
        return {}
    times = [p["time"] for p in points]
    if db == "switch":
        columns = {}
        for port in ("1", "2", "3", "4", "sfp_lan"):
            if any(p.get(f"tx_{port}") or p.get(f"rx_{port}") for p in points):
                name = f"Port {'SFP+' if port == 'sfp_lan' else port}"
                # What the switch sends is what the device downloads
                columns[f"{name} ↓"], columns[f"{name} ↑"] = f"tx_{port}", f"rx_{port}"
    elif db == "temp":
        columns = {k: k for k in sorted(points[0]) if k.startswith("temp_")}
    else:
        columns = {"Download": "rate_down", "Upload": "rate_up"}
    return {label: (times, [p.get(key, 0) for p in points]) for label, key in columns.items()}


def missed_calls(session, since):
    return [c for c in session.get("call/log/") or [] if c.get("type") == "missed" and c.get("datetime", 0) >= since]


def versions(session):
    """(name, firmware) of the box and of its repeaters."""
    system = session.get("system/")
    result = [(system.get("model_info", {}).get("pretty_name", "Freebox"), system.get("firmware_version", "?"))]
    return result + [(r.get("name", "Repeater"), r.get("firmware_version", "?")) for r in session.get("repeater/") or []]


def topology(devices):
    """{access point: {port or band: [devices]}} of the active devices."""
    tree = {}
    for d in sorted((d for d in devices if d.active), key=lambda d: (d.link, (d.name or d.mac).lower())):
        access_point, _, link = d.link.partition(" · ")
        if access_point.startswith("Port "):    # A port of the box is named alone
            access_point, link = "Box", access_point
        tree.setdefault(access_point or "Box", {}).setdefault(link or "Unknown link", []).append(d)
    return tree


def smooth(values, width):
    """Centred moving average; the window shrinks at both ends so the curve is not shifted."""
    half = width // 2
    return [sum(part) / len(part) for part in (values[max(i - half, 0):i + half + 1] for i in range(len(values)))]
