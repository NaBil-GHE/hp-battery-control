"""Command line interface."""

import argparse
import json
import sys
import time

# history, events and service pull in sqlite3 and subprocess; they are imported
# where used so that the status command the window polls stays light.
from . import __version__, firmware, monitor, profiles, safety, system, userdata
from .sysfs import ERROR_NAMES, EXIT_FAILED, EXIT_UNSUPPORTED, CliError, read

SCHEMA_VERSION = 1


def status():
    found = [monitor.readings(b) for b in monitor.batteries()]
    if not found:
        raise CliError("no battery found", EXIT_UNSUPPORTED)
    primary = {k: v for k, v in found[0].items() if k != "name"}
    value = firmware.current()
    blocked = safety.write_block_reason()
    return {
        "schema_version": SCHEMA_VERSION,
        "version": __version__,
        "device": system.device(),
        "ac_online": monitor.mains_online(),
        **primary,
        "battery": found[0]["name"],
        "batteries": found,
        "profile": firmware.profile_name(value),
        "battery_health_manager": value,
        "available_profiles": list(firmware.available_profiles()) if firmware.writable() else [],
        "fast_charge": firmware.attribute("Fast Charge"),
        "adaptive_optimizer_status": firmware.attribute("Adaptive Battery Optimizer Status"),
        "pending_reboot": read(firmware.attributes() / "pending_reboot") == "1",
        "restorable": profiles.restorable(),
        "write_blocked": blocked is not None,
        "write_block_reason": blocked,
        "last_change": profiles.last_change(),
    }


def capabilities():
    bats = monitor.batteries()
    behaviours = sorted({word.strip("[]")
                         for b in bats for word in (read(b / "charge_behaviour") or "").split()})
    blocked = safety.write_block_reason()
    password = read(firmware.attributes().parent / "authentication/Setup Password/is_enabled")
    return {
        "schema_version": SCHEMA_VERSION,
        "true_bypass": False,
        "states": system.states(),
        "batteries": [b.name for b in bats],
        "charge_behaviour": behaviours,
        "start_threshold": any((b / "charge_control_start_threshold").exists() for b in bats),
        "end_threshold": any((b / "charge_control_end_threshold").exists() for b in bats),
        "firmware_driver": firmware.attributes().is_dir(),
        "health_profile_attribute": firmware.current() is not None,
        "profile_writable": firmware.writable(),
        "available_profiles": list(firmware.available_profiles()),
        "setup_password_set": None if password is None else password == "1",
        "write_blocked": blocked is not None,
        "write_block_reason": blocked,
        "notes": [
            "true_bypass: no supported interface to request or verify it.",
            "Profile writes use hp-bioscfg; this firmware may reject them. "
            "F10 setup is the fallback.",
            "The effect of the health profile on charging has not been verified.",
        ],
    }


def _text(value):
    if value is None:
        return "unknown"
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, list):
        return ", ".join(v["name"] if isinstance(v, dict) else str(v) for v in value) or "none"
    if isinstance(value, dict):
        return ", ".join(f"{k}={_text(v)}" for k, v in value.items())
    return str(value)


def show(data, as_json):
    if as_json:
        print(json.dumps(data, indent=2))
        return
    for key, value in data.items():
        empty = value is None and key in ("write_block_reason", "last_change")
        print(f"{key:30} {'none' if empty else _text(value)}")


def settings():
    from . import service
    return {"schema_version": SCHEMA_VERSION, **userdata.load(),
            "monitoring": service.enabled()}


def sample():
    """One background measurement: history, then notifications."""
    from . import events, history
    userdata.require_unprivileged()
    config = userdata.load()
    batteries = [monitor.readings(b) for b in monitor.batteries()]
    if not batteries:
        raise CliError("no battery found", EXIT_UNSUPPORTED)
    now = time.time()
    db = history.connect()
    try:
        history.record(db, now, batteries, monitor.mains_online(), config)
    finally:
        db.close()
    events.process(batteries[0], profiles.last_change(), config, now)


def report(args):
    from . import history
    userdata.require_unprivileged()
    config = userdata.load()
    interval = config["interval_seconds"]
    until = int(time.time())
    since = until - int(args.hours * 3600)
    db = history.connect()
    try:
        samples = history.rows(db, since, until)
    finally:
        db.close()
    if args.command == "export":
        if args.format == "csv":
            print(history.to_csv(samples), end="")
        else:
            print(json.dumps({"schema_version": SCHEMA_VERSION, "samples": samples}))
    else:
        show({"schema_version": SCHEMA_VERSION, "since": since, "until": until,
              "points": history.series(samples, since, until, args.points, interval),
              **history.statistics(samples, interval)}, args.json)


def positive(text):
    value = float(text)
    if not 0 < value <= 24 * 366:
        raise argparse.ArgumentTypeError("out of range")
    return value


def parser():
    top = argparse.ArgumentParser(
        prog="battery-control",
        description="Battery status and firmware health profile control for HP laptops.")
    sub = top.add_subparsers(dest="command", required=True)
    top.add_argument("--version", action="version", version=__version__)
    for name in ("status", "capabilities", "diagnostics"):
        sub.add_parser(name).add_argument("--json", action="store_true")
    sub.add_parser("bypass").add_argument("state", choices=["on", "off"])
    sub.add_parser("limit").add_argument("percent", type=int)
    sub.add_parser("profile").add_argument("name", choices=list(firmware.PROFILES))
    sub.add_parser("restore")
    past = sub.add_parser("history", help="recorded samples and statistics")
    past.add_argument("--hours", type=positive, default=24)
    past.add_argument("--points", type=int, default=200)
    past.add_argument("--json", action="store_true")
    export = sub.add_parser("export", help="print recorded samples")
    export.add_argument("format", choices=["csv", "json"])
    export.add_argument("--hours", type=positive, default=24 * 30)
    config = sub.add_parser("config").add_subparsers(dest="action", required=True)
    config.add_parser("get").add_argument("--json", action="store_true")
    change = config.add_parser("set")
    change.add_argument("key", choices=[*userdata.INTEGERS, *userdata.CHOICES])
    change.add_argument("value")
    config.add_parser("reset")
    sub.add_parser("monitoring").add_argument("state", choices=["on", "off", "status"])
    sub.add_parser("monitor", help="record one sample (used by the timer)")
    sub.add_parser("notify-failure")
    sub.add_parser("clear-history")
    return top


def run(args):
    if args.command == "status":
        show(status(), args.json)
    elif args.command == "capabilities":
        show(capabilities(), args.json)
    elif args.command == "bypass":
        raise CliError("Bypass Charging is not supported: no interface on this system "
                       "controls or verifies it.", EXIT_UNSUPPORTED)
    elif args.command == "limit":
        raise CliError("custom charge limits are not supported: this tool sets no charge "
                       "threshold. See 'profile health'.", EXIT_UNSUPPORTED)
    elif args.command == "profile":
        print(profiles.set_profile(args.name))
    elif args.command == "restore":
        print(profiles.restore())
    elif args.command == "diagnostics":
        show({"schema_version": SCHEMA_VERSION, **system.diagnostics()}, args.json)
    elif args.command in ("history", "export"):
        report(args)
    elif args.command == "config":
        from . import service
        if args.action == "get":
            show(settings(), args.json)
        elif args.action == "set":
            userdata.set_value(args.key, args.value)
            if args.key == "interval_seconds" and service.enabled():
                service.enable()
        else:
            userdata.reset()
    elif args.command == "monitoring":
        from . import service
        if args.state == "on":
            service.enable()
        elif args.state == "off":
            service.disable()
        print("on" if service.enabled() else "off")
    elif args.command == "monitor":
        sample()
    elif args.command == "notify-failure":
        from . import events
        config = userdata.load()
        if config["notifications"]:
            events.send("failure", language=config["language"])
    else:
        from . import history
        userdata.require_unprivileged()
        for suffix in ("", "-wal", "-shm"):
            history.path().with_name(history.path().name + suffix).unlink(missing_ok=True)


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        run(args)
    except CliError as exc:
        return fail(args, str(exc), exc.code)
    except Exception as exc:  # A traceback would break JSON consumers.
        return fail(args, f"{type(exc).__name__}: {exc}", EXIT_FAILED)
    return 0


def fail(args, message, code):
    print(f"battery-control: {message}", file=sys.stderr)
    if getattr(args, "json", False):
        print(json.dumps({"schema_version": SCHEMA_VERSION,
                          "error": {"code": ERROR_NAMES[code], "message": message}}))
    return code
