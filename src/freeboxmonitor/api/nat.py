"""Port redirections."""
import csv
import io
import ipaddress
from dataclasses import dataclass, replace  # noqa: F401 (replace is part of the module interface)

from freeboxmonitor.api.sheet import guard, unguard

CSV_COLUMNS = ["enabled", "proto", "wan_start", "wan_end", "lan_ip", "lan_port", "src_ip", "comment"]


@dataclass
class Redirection:
    id: int
    enabled: bool
    proto: str
    wan_start: int
    wan_end: int
    lan_ip: str
    lan_port: int
    src_ip: str = ""        # Empty: any source
    comment: str = ""
    hostname: str = ""


def read(session):
    return [Redirection(r["id"], r.get("enabled", False), r.get("ip_proto", "tcp"), r.get("wan_port_start", 0),
                        r.get("wan_port_end", 0), r.get("lan_ip", ""), r.get("lan_port", 0),
                        "" if r.get("src_ip") == "0.0.0.0" else r.get("src_ip", ""), r.get("comment", ""),
                        r.get("hostname", "")) for r in session.get("fw/redir/") or []]


def _is_ip(text):
    try:
        ipaddress.IPv4Address(text)
        return True
    except ValueError:
        return False


def validate(rule):
    """Error message, empty when valid."""
    if rule.proto not in ("tcp", "udp"):
        return "Invalid protocol."
    if not all(1 <= p <= 65535 for p in (rule.wan_start, rule.wan_end, rule.lan_port)):
        return "Ports must be between 1 and 65535."
    if rule.wan_end < rule.wan_start:
        return "The range start is after its end."
    if not _is_ip(rule.lan_ip) or (rule.src_ip and not _is_ip(rule.src_ip)):
        return "Invalid IP address."
    return ""


def save(session, rule):
    body = {"enabled": rule.enabled, "ip_proto": rule.proto, "wan_port_start": rule.wan_start,
            "wan_port_end": rule.wan_end, "lan_ip": rule.lan_ip, "lan_port": rule.lan_port,
            "src_ip": rule.src_ip or "0.0.0.0", "comment": rule.comment}
    if rule.id is None:
        session.post("fw/redir/", body)
    else:
        session.put(f"fw/redir/{rule.id}", body)


def set_enabled(session, rule_id, on):
    session.put(f"fw/redir/{rule_id}", {"enabled": on})


def delete(session, rule_id):
    session.delete(f"fw/redir/{rule_id}")


def to_csv(rules):
    output = io.StringIO()
    writer = csv.writer(output, delimiter=";", lineterminator="\n")
    writer.writerow(CSV_COLUMNS)
    # The comment is the only free text, the other columns are validated
    writer.writerows([*(getattr(r, c) for c in CSV_COLUMNS[:-1]), guard(r.comment)] for r in rules)
    return output.getvalue()


def from_csv(text):
    """All rules or none: ValueError names the first bad line."""
    rows = list(csv.reader(io.StringIO(text), delimiter=";"))
    if not rows or rows[0] != CSV_COLUMNS:
        raise ValueError(f"1: expected the columns {';'.join(CSV_COLUMNS)}")
    rules = []
    for number, row in enumerate(rows[1:], 2):
        if not row:
            continue
        try:
            enabled, proto, start, end, lan_ip, port, src_ip, comment = row
            if enabled not in ("True", "False"):
                raise ValueError("enabled")
            rule = Redirection(None, enabled == "True", proto.lower(), int(start), int(end), lan_ip, int(port),
                               src_ip, unguard(comment))
        except ValueError as e:
            raise ValueError(f"{number}: {e}") from e
        if error := validate(rule):
            raise ValueError(f"{number}: {error}")
        rules.append(rule)
    return rules
