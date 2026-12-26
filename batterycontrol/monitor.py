"""Read-only battery and mains readings."""

from . import sysfs
from .sysfs import number, read


def _supplies():
    try:
        return sorted((sysfs.SYSFS / "class/power_supply").iterdir())
    except OSError:
        return []


def batteries():
    """System batteries. Peripheral batteries (scope=Device) are skipped."""
    return [s for s in _supplies()
            if read(s / "type") == "Battery"
            and read(s / "scope") != "Device"
            and read(s / "present") != "0"]


def mains_online():
    """True if any mains supply is online, None if that cannot be told."""
    values = [read(s / "online") for s in _supplies() if read(s / "type") == "Mains"]
    if "1" in values:
        return True
    return False if "0" in values else None


def _percent(part, whole):
    if part is None or not whole:
        return None
    return round(100 * part / whole, 1)


def readings(bat):
    """One battery. Drivers report either charge_* (Ah) or energy_* (Wh)."""
    volts = number(bat / "voltage_now", 1e6)
    amps = number(bat / "current_now", 1e6)
    watts = number(bat / "power_now", 1e6)
    if watts is None and None not in (volts, amps):
        watts = volts * amps
    charge = [number(bat / f"charge_{n}", 1000) for n in ("now", "full", "full_design")]
    energy = [number(bat / f"energy_{n}", 1e6) for n in ("now", "full", "full_design")]
    now, full, design = charge if charge[1] is not None else energy
    status = read(bat / "status")
    # An estimate from the present rate, not a prediction.
    rate = amps * 1000 if charge[1] is not None and amps is not None else (
        watts if charge[1] is None else None)
    left = None
    if rate and abs(rate) > 0.001 and now is not None:
        if status == "Discharging":
            left = round(now / abs(rate) * 60)
        elif status == "Charging" and full is not None and full >= now:
            left = round((full - now) / abs(rate) * 60)
    return {
        "name": bat.name,
        "status": status,
        "capacity_percent": number(bat / "capacity"),
        "current_a": amps,
        "voltage_v": volts,
        "battery_power_w": None if watts is None else round(watts, 2),
        "charge_now_mah": charge[0],
        "charge_full_mah": charge[1],
        "charge_full_design_mah": charge[2],
        "energy_now_wh": energy[0],
        "energy_full_wh": energy[1],
        "energy_full_design_wh": energy[2],
        "charge_now_over_full_percent": _percent(now, full),
        "health_percent": _percent(full, design),
        "cycle_count": number(bat / "cycle_count"),
        "temperature_c": number(bat / "temp", 10),
        "time_remaining_min": left,
        "manufacturer": read(bat / "manufacturer"),
        "model_name": read(bat / "model_name"),
    }
