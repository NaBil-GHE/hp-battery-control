"""Turn changes between two samples into notifications, without repeating them."""

import shutil
import subprocess

from . import userdata

MESSAGES = {
    "low": ("Battery low", "البطارية منخفضة", "{percent}%"),
    "high": ("Battery level reached", "وصلت البطارية للنسبة المحددة",
             "{percent}% (this tool does not stop charging / الأداة لا توقف الشحن)"),
    "charging_started": ("Charging started", "بدأ الشحن", "{percent}%"),
    "charging_stopped": ("Charging stopped", "توقف الشحن", "{percent}%"),
    "reboot_required": ("Restart needed", "يلزم إعادة التشغيل",
                        "The profile change is not verified yet. / تغيير الوضع لم يتأكد بعد."),
    "verified": ("Profile still set after restart", "الوضع باقٍ بعد إعادة التشغيل",
                 "The firmware reports the requested profile."),
    "differs": ("Profile differs after restart", "الوضع مختلف بعد إعادة التشغيل",
                "The firmware does not report the requested profile."),
    "failure": ("Battery profile change failed", "فشل تغيير وضع البطارية",
                "Open Battery Control for details."),
}


def evaluate(previous, reading, change, config, now):
    """Returns (event kinds, state to keep for next time)."""
    percent, status = reading["capacity_percent"], reading["status"]
    verification = change["verification"] if change else None
    found = []
    low, high = config["notify_low_percent"], config["notify_high_percent"]
    before = previous.get("percent")
    if percent is not None:
        crossed_low = before is None or before > low
        if low and status == "Discharging" and percent <= low and crossed_low:
            found.append("low")
        crossed_high = before is None or before < high
        if high and status == "Charging" and percent >= high and crossed_high:
            found.append("high")
    if config["notify_charging"] and previous.get("status") and status:
        if status == "Charging" != previous["status"]:
            found.append("charging_started")
        elif previous["status"] == "Charging" != status:
            found.append("charging_stopped")
    if config["notify_profile"] and verification != previous.get("verification"):
        kind = {"pending_restart": "reboot_required", "confirmed": "verified",
                "differs": "differs"}.get(verification)
        if kind:
            found.append(kind)

    sent = dict(previous.get("sent") or {})
    due = [k for k in found
           if k not in sent or now - sent[k] >= config["cooldown_minutes"] * 60]
    sent.update({k: now for k in due})
    state = {"percent": percent, "status": status, "verification": verification, "sent": sent}
    return due, state


def send(kind, percent=None, language="en"):
    """Desktop notification, if notify-send is installed."""
    program = shutil.which("notify-send")
    if not program:
        return False
    english, arabic, body = MESSAGES[kind]
    text = body.format(percent="?" if percent is None else round(percent))
    done = subprocess.run([program, "--app-name=Battery Control", "--icon=battery",
                           arabic if language == "ar" else english, text], check=False)
    return done.returncode == 0


def process(reading, change, config, now):
    if not config["notifications"]:
        return []
    file = userdata.state_dir() / "events.json"
    with userdata.locked("events"):
        kinds, state = evaluate(userdata.read_json(file), reading, change, config, now)
        userdata.write_json(file, state)
    for kind in kinds:
        send(kind, reading["capacity_percent"], config["language"])
    return kinds
