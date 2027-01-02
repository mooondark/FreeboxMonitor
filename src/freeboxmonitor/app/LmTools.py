"""Logging and value formatting."""
import datetime
import logging
import re
import time

log = logging.getLogger("freeboxmonitor")


_logged = {}        # Message: when it was last written


def error(*args):
    """The same failure comes back every few seconds: written once an hour, not to push the others out of the file."""
    message = " ".join(map(str, args))
    key = re.sub(r"0x[0-9a-fA-F]+", "", message)        # Object addresses change with each attempt
    now = time.monotonic()
    if now - _logged.get(key, float("-inf")) >= 3600:
        _logged[key] = now
        log.error(message)


def fmt_bytes(value, suffix=""):
    if value is None:
        return ""
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024:
            return f"{value:.0f} {unit}{suffix}" if unit == "B" else f"{value:.1f} {unit}{suffix}"
        value /= 1024
    return f"{value:.1f} TB{suffix}"


def fmt_time(timestamp):
    return datetime.datetime.fromtimestamp(timestamp).strftime("%d/%m/%Y %H:%M:%S") if timestamp else ""
