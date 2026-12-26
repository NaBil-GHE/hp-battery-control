"""What this machine is and what can be done on it. Read-only."""

from . import __version__, firmware, monitor, profiles, safety, sysfs
from .sysfs import read


def device():
    dmi = sysfs.SYSFS / "class/dmi/id"
    return {"vendor": read(dmi / "sys_vendor"), "product": read(dmi / "product_name"),
            "bios_version": read(dmi / "bios_version")}


def distribution():
    values = {}
    for line in (read(sysfs.ETC / "os-release") or "").splitlines():
        key, separator, value = line.partition("=")
        if separator:
            values[key] = value.strip("\"'")
    return values.get("PRETTY_NAME") or values.get("ID")


def drivers():
    return {name: (sysfs.SYSFS / "module" / name).is_dir()
            for name in ("hp_bioscfg", "hp_wmi")}


def states():
    """supported | unsupported | read_only | unknown | blocked_for_safety |
    requires_authorization | pending_verification"""
    if not firmware.attributes().is_dir():
        writing = "unsupported"
    elif firmware.current() is None:
        writing = "unknown"
    elif not firmware.available_profiles():
        writing = "unsupported"
    elif not firmware.writable():
        writing = "read_only"
    elif safety.write_block_reason():
        writing = "blocked_for_safety"
    else:
        writing = "requires_authorization"
    change = profiles.last_change()
    pending = change and change["verification"] == "pending_restart"
    return {
        "monitoring": "supported" if monitor.batteries() else "unsupported",
        "profile_write": writing,
        "verification": "pending_verification" if pending else "unknown",
        "charge_thresholds": "unsupported",
        "bypass_charging": "unsupported",
    }


def diagnostics():
    """Safe to paste into a bug report: no serial numbers, host or user names."""
    keep = ("name", "manufacturer", "model_name", "status", "capacity_percent",
            "health_percent", "cycle_count", "voltage_v", "battery_power_w")
    return {
        "tool_version": __version__,
        "device": device(),
        "kernel": safety.kernel_release(),
        "distribution": distribution(),
        "drivers": drivers(),
        "states": states(),
        "firmware_value": firmware.current(),
        "available_profiles": list(firmware.available_profiles()),
        "write_block_reason": safety.write_block_reason(),
        "last_change": profiles.last_change(),
        "restorable": profiles.restorable(),
        "batteries": [{k: v for k, v in monitor.readings(b).items() if k in keep}
                      for b in monitor.batteries()],
    }
