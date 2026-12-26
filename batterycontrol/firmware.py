"""HP firmware attributes: detect what exists, and write the one that is allowed."""

import errno
import os
import stat

from . import safety, sysfs
from .sysfs import EXIT_PERMISSION, EXIT_UNSUPPORTED, CliError, read

# The only attribute this tool ever writes.
ATTRIBUTE = "Battery Health Manager"

# Exact value strings accepted per profile. A machine supports a profile only if
# its own possible_values lists one of them. The first of each was seen on an
# EliteBook 840 G8; the second is from HP's developer documentation and has not
# been tested with this tool.
PROFILES = {
    "health": ("Maximize Battery Health Management", "Maximize my battery health"),
    "automatic": ("Let HP Manage My Battery Health", "Let HP manage my battery charging"),
    "capacity": ("Minimize Battery Health Management", "Maximize my battery duration"),
}


def attributes():
    return sysfs.SYSFS / "class/firmware-attributes/hp-bioscfg/attributes"


def attribute(name):
    return read(attributes() / name / "current_value")


def current():
    return attribute(ATTRIBUTE)


def profile_name(value):
    return next((k for k, values in PROFILES.items() if value in values), None)


def available_profiles():
    """Map of profile name to the value string this firmware offers for it."""
    offered = (read(attributes() / ATTRIBUTE / "possible_values") or "").split(";")
    return {name: value
            for name, values in PROFILES.items()
            for value in values if value in offered}


def writable():
    """Whether the driver exposes the attribute as writable (it uses 0444 if not)."""
    try:
        mode = os.stat(attributes() / ATTRIBUTE / "current_value").st_mode
    except OSError:
        return False
    return bool(mode & stat.S_IWUSR)


def check_can_write():
    """Raise unless a write is both safe and supported."""
    reason = safety.write_block_reason()
    if reason:
        raise CliError(f"not writing: {reason}", EXIT_UNSUPPORTED)
    if current() is None:
        raise CliError("this system has no readable HP Battery Health Manager attribute "
                       "(is hp_bioscfg loaded?)", EXIT_UNSUPPORTED)
    if not writable():
        raise CliError("the firmware marks Battery Health Manager read-only", EXIT_UNSUPPORTED)


def write(value):
    """Write an allowlisted profile value and check what the driver reports back."""
    if value not in available_profiles().values():
        raise CliError(f"firmware does not offer {value!r}", EXIT_UNSUPPORTED)
    check_can_write()
    data = value.encode()
    try:
        fd = os.open(attributes() / ATTRIBUTE / "current_value", os.O_WRONLY | os.O_TRUNC)
        try:
            written = os.write(fd, data)
        finally:
            os.close(fd)
    except PermissionError as exc:
        # Also covers EACCES returned by the firmware when a BIOS password is set.
        raise CliError("permission denied: run with sudo (a BIOS password also "
                       "causes this)", EXIT_PERMISSION) from exc
    except OSError as exc:
        if exc.errno == errno.EINVAL:
            raise CliError(
                "the BIOS rejected the change (EINVAL).\n"
                "See 'journalctl -k | grep hp_bioscfg'. Change it in BIOS setup instead:\n"
                "F10 > Advanced > Power Management Options > Battery Health Manager.") from exc
        raise CliError(f"write failed: {exc}") from exc
    if written != len(data):
        raise CliError("the write was cut short; check 'battery-control status'")
    if current() != value:
        raise CliError("write was accepted but the value did not change")
