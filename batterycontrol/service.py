"""Optional background sampling: a user systemd timer around 'monitor'."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

from . import userdata
from .sysfs import CliError

UNIT = "hp-battery-control"


def units_dir():
    return userdata.config_dir().parent / "systemd/user"


def _systemctl(*arguments, check=True):
    program = shutil.which("systemctl")
    if not program:
        raise CliError("background monitoring needs systemd")
    done = subprocess.run([program, "--user", *arguments], capture_output=True, text=True,
                          check=False)
    if check and done.returncode:
        raise CliError(f"systemctl failed: {done.stderr.strip()}")
    return done


def enabled():
    return (units_dir() / f"{UNIT}.timer").exists()


def enable():
    userdata.require_unprivileged()
    program = os.path.abspath(sys.argv[0])
    if any(c in program for c in "\"\\\n%"):
        raise CliError("cannot use this install path in a systemd unit")
    interval = userdata.load()["interval_seconds"]
    directory = units_dir()
    directory.mkdir(parents=True, exist_ok=True)
    Path(directory / f"{UNIT}.service").write_text(
        "[Unit]\nDescription=Record one battery sample\n\n"
        f'[Service]\nType=oneshot\nExecStart="{program}" monitor\nNice=10\n')
    Path(directory / f"{UNIT}.timer").write_text(
        "[Unit]\nDescription=Battery history sampling\n\n"
        f"[Timer]\nOnStartupSec=30\nOnUnitActiveSec={interval}\nAccuracySec={max(5, interval // 6)}\n"
        "\n[Install]\nWantedBy=timers.target\n")
    _systemctl("daemon-reload")
    _systemctl("enable", f"{UNIT}.timer")
    _systemctl("restart", f"{UNIT}.timer")


def disable():
    userdata.require_unprivileged()
    if enabled():
        _systemctl("disable", "--now", f"{UNIT}.timer", check=False)
        for suffix in ("timer", "service"):
            (units_dir() / f"{UNIT}.{suffix}").unlink(missing_ok=True)
        _systemctl("daemon-reload", check=False)
