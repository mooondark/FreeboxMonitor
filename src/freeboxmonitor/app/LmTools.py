"""Logging and value formatting."""
import datetime
import logging

log = logging.getLogger("freeboxmonitor")


def error(*args):
    log.error(" ".join(map(str, args)))


def log_debug(level, *args):
    log.debug(" ".join(map(str, args)))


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
