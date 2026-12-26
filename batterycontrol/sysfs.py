"""Filesystem roots, tolerant readers and the error type shared by all modules."""

import os
from pathlib import Path


def _root(variable, default):
    # Overrides exist for tests and are ignored for root.
    if os.geteuid() == 0:
        return Path(default)
    return Path(os.environ.get(variable, default))


SYSFS = _root("BATTERY_CONTROL_SYSFS", "/sys")
STATE = _root("BATTERY_CONTROL_STATE", "/var/lib/battery-control")
PROC = Path("/proc")
ETC = Path("/etc")

EXIT_FAILED = 1
EXIT_UNSUPPORTED = 3
EXIT_PERMISSION = 4
EXIT_BUSY = 5

ERROR_NAMES = {
    EXIT_FAILED: "failed",
    EXIT_UNSUPPORTED: "unsupported",
    EXIT_PERMISSION: "permission",
    EXIT_BUSY: "busy",
}


class CliError(Exception):
    def __init__(self, message, code=EXIT_FAILED):
        super().__init__(message)
        self.code = code


def read(path):
    """File contents without surrounding whitespace, or None if unreadable."""
    try:
        return path.read_text().strip()
    except (OSError, UnicodeError):
        return None


def number(path, scale=1):
    try:
        return int(read(path)) / scale
    except (TypeError, ValueError):
        return None
