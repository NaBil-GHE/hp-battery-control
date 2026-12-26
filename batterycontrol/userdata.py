"""Per-user settings and files. Never used with root privileges."""

import contextlib
import fcntl
import json
import os
from pathlib import Path

from .sysfs import EXIT_PERMISSION, CliError

NAME = "hp-battery-control"

# key: (default, minimum, maximum) for integers, (default, choices) otherwise.
INTEGERS = {
    "interval_seconds": (60, 30, 3600),
    "retention_days": (30, 1, 365),
    "refresh_seconds": (10, 2, 60),
    "notify_low_percent": (20, 0, 50),
    "notify_high_percent": (0, 0, 100),
    "cooldown_minutes": (30, 1, 1440),
}
CHOICES = {
    "language": ("auto", ("auto", "ar", "en")),
    "notifications": (False, (False, True)),
    "notify_charging": (True, (False, True)),
    "notify_profile": (True, (False, True)),
}


def require_unprivileged():
    if os.geteuid() == 0:
        raise CliError("this command keeps per-user data; run it without sudo",
                       EXIT_PERMISSION)


def directory(variable, fallback):
    base = os.environ.get(variable) or ""
    root = Path(base) if base.startswith("/") else Path.home() / fallback
    return root / NAME


def config_dir():
    return directory("XDG_CONFIG_HOME", ".config")


def data_dir():
    return directory("XDG_DATA_HOME", ".local/share")


def state_dir():
    return directory("XDG_STATE_HOME", ".local/state")


def write_json(path, data):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    temporary.write_text(json.dumps(data, indent=2))
    os.replace(temporary, path)


def read_json(path):
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


@contextlib.contextmanager
def locked(name):
    state_dir().mkdir(mode=0o700, parents=True, exist_ok=True)
    with open(state_dir() / f"{name}.lock", "w") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def _valid(key, value):
    if key in INTEGERS:
        _, low, high = INTEGERS[key]
        return type(value) is int and low <= value <= high
    return key in CHOICES and type(value) is type(CHOICES[key][0]) and value in CHOICES[key][1]


def load():
    """Settings, with anything missing or invalid replaced by its default."""
    stored = read_json(config_dir() / "config.json")
    keys = {**INTEGERS, **CHOICES}
    return {k: stored[k] if k in stored and _valid(k, stored[k]) else v[0]
            for k, v in keys.items()}


def set_value(key, text):
    require_unprivileged()
    if key in INTEGERS:
        try:
            value = int(text)
        except ValueError:
            value = None
    elif key in CHOICES and isinstance(CHOICES[key][0], bool):
        value = {"true": True, "false": False}.get(text)
    else:
        value = text
    if not _valid(key, value):
        raise CliError(f"invalid setting: {key}={text}")
    data = load()
    data[key] = value
    write_json(config_dir() / "config.json", data)


def reset():
    require_unprivileged()
    (config_dir() / "config.json").unlink(missing_ok=True)
