"""Change the health profile, keeping what is needed to undo it."""

import json
import os

from . import firmware, safety, sysfs
from .sysfs import EXIT_UNSUPPORTED, CliError, read


def _original():
    return sysfs.STATE / "original-profile"


def _last_change():
    return sysfs.STATE / "last-change.json"


def _store(path, text):
    """Replace a state file atomically, readable by everyone, writable by owner."""
    temporary = path.with_name(path.name + ".tmp")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o644)
    try:
        os.fchmod(fd, 0o644)
        os.write(fd, text.encode())
        os.fsync(fd)
    finally:
        os.close(fd)
    os.replace(temporary, path)


def saved_original():
    """The value to restore, or None if there is none or it is not a known value."""
    value = read(_original())
    return value if firmware.profile_name(value) else None


def restorable():
    return saved_original() is not None


def last_change():
    """The most recent write made by this tool.

    The driver only caches what was written, so a read in the same boot proves
    little. After a restart it reads the firmware again: that is the real check.
    """
    try:
        data = json.loads(read(_last_change()) or "")
        value, boot = data["value"], data["boot_id"]
    except (ValueError, KeyError, TypeError):
        return None
    if boot == safety.boot_id():
        state = "pending_restart"
    else:
        state = "confirmed" if firmware.current() == value else "differs"
    return {"profile": firmware.profile_name(value), "verification": state}


def _write_and_record(value):
    firmware.write(value)
    try:
        _store(_last_change(), json.dumps({"value": value, "boot_id": safety.boot_id()}))
    except OSError:
        pass  # The change itself succeeded; only the later check is lost.


def set_profile(name):
    """Returns a message for the user."""
    offered = firmware.available_profiles()
    if firmware.profile_name(firmware.current()) == name:
        return f"profile is already '{name}'"
    safety.require_trusted_code()
    firmware.check_can_write()
    if name not in offered:
        raise CliError(f"this firmware does not offer the '{name}' profile", EXIT_UNSUPPORTED)
    with safety.exclusive():
        current = firmware.current()
        if current == offered[name]:
            return f"profile is already '{name}'"
        created = False
        if saved_original() is None:
            # Never change a setting that could not be put back afterwards.
            if current not in offered.values():
                raise CliError(f"not writing: the current value {current!r} is not one this "
                               "tool can restore", EXIT_UNSUPPORTED)
            try:
                _store(_original(), current + "\n")
            except OSError as exc:
                raise CliError(f"not writing: cannot save the original profile: {exc}") from exc
            created = True
        try:
            _write_and_record(offered[name])
        except CliError:
            # Drop the saved copy only when the setting is certainly unchanged.
            if created and firmware.current() == current:
                _original().unlink(missing_ok=True)
            raise
    return f"profile set to '{name}'. Reboot, then check 'battery-control status'."


def restore():
    """Returns a message for the user."""
    if not _original().exists():
        return "nothing to restore: this tool has not changed any setting"
    safety.require_trusted_code()
    with safety.exclusive():
        value = saved_original()
        if value is None:
            raise CliError(f"the saved profile in {_original()} is empty or unknown; "
                           "set it in BIOS setup (F10), then delete that file")
        if firmware.current() != value:
            _write_and_record(value)
        _original().unlink(missing_ok=True)
    return f"restored: {value}"
