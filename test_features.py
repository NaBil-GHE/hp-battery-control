"""History, statistics, notifications, settings, capability states. Fake data only."""

import json
import os
import sqlite3
import sys
import unittest
from unittest import mock

sys.dont_write_bytecode = True

from batterycontrol import events, firmware, history, service, sysfs, system, userdata  # noqa: E402
from test_battery_control import AUTOMATIC, Fake  # noqa: E402

NOW = 1_800_000_000


def reading(percent=50, status="Discharging", power=10.0, name="BAT0", health=65.7):
    return {"name": name, "capacity_percent": percent, "status": status,
            "battery_power_w": power, "voltage_v": 11.5, "health_percent": health,
            "temperature_c": None, "cycle_count": 189}


class User(Fake):
    def setUp(self):
        super().setUp()
        env = {f"XDG_{n}_HOME": str(self.root / n.lower()) for n in ("CONFIG", "DATA", "STATE")}
        patcher = mock.patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.config = userdata.load()

    def database(self):
        db = history.connect()
        self.addCleanup(db.close)
        return db


class History(User):
    def test_unchanged_readings_are_not_rewritten(self):
        db = self.database()
        written = [history.record(db, NOW + 60 * i, [reading()], False, self.config)
                   for i in range(11)]
        self.assertEqual(sum(written), 2)  # first, then the heartbeat at 600 s
        self.assertEqual(history.record(db, NOW + 660, [reading(49)], False, self.config), 1)

    def test_several_batteries(self):
        db = self.database()
        both = [reading(), reading(name="BAT1", percent=90)]
        self.assertEqual(history.record(db, NOW, both, True, self.config), 2)
        self.assertEqual([r["percent"] for r in history.rows(db, 0, battery="BAT1")], [90])
        self.assertEqual([r["battery"] for r in history.rows(db, 0)], ["BAT0"])

    def test_retention_and_row_bound(self):
        db = self.database()
        history.record(db, NOW - 40 * 86400, [reading()], False, self.config)
        history.record(db, NOW, [reading(49)], False, self.config)
        self.assertEqual(len(history.rows(db, 0)), 1)
        with mock.patch.object(history, "MAX_ROWS", 3):
            for i in range(1, 6):
                history.record(db, NOW + i, [reading(49 - i)], False, self.config)
        self.assertEqual([r["percent"] for r in history.rows(db, 0)], [46, 45, 44])

    def test_missing_data_is_a_gap_not_a_zero(self):
        samples = [{"ts": NOW, "percent": 80, "power_w": None, "health": 65,
                    "temperature_c": None},
                   {"ts": NOW + 7200, "percent": 60, "power_w": 5, "health": 65,
                    "temperature_c": None}]
        points = history.series(samples, NOW, NOW + 7200, 100, 60)
        self.assertEqual([p and p["percent"] for p in points], [80, None, 60])
        self.assertIsNone(points[0]["power_w"])

    def test_statistics(self):
        db = self.database()
        for i in range(21):  # 20 minutes, 1 % a minute
            history.record(db, NOW + 60 * i, [reading(80 - i, power=12)], False, self.config)
        history.record(db, NOW + 1260, [reading(60, "Charging", 30)], True, self.config)
        history.record(db, NOW + 1320, [reading(62, "Charging", 20)], True, self.config)
        stats = history.statistics(history.rows(db, 0), 60)
        self.assertEqual(stats["average_discharge_w"], 12)
        self.assertEqual(stats["average_charge_w"], 25)
        self.assertEqual(stats["observed_full_runtime_min"], 100)
        self.assertEqual([s["kind"] for s in stats["sessions"]], ["Discharging", "Charging"])
        self.assertIsNone(history.statistics([], 60)["observed_full_runtime_min"])

    def test_corrupt_database_is_set_aside(self):
        history.path().parent.mkdir(parents=True)
        history.path().write_bytes(b"this is not a database" * 100)
        db = self.database()
        history.record(db, NOW, [reading()], False, self.config)
        self.assertEqual(len(history.rows(db, 0)), 1)
        self.assertTrue(history.path().with_name("history.db.corrupt").exists())

    def test_migration_from_an_older_schema(self):
        history.path().parent.mkdir(parents=True)
        old = sqlite3.connect(history.path())
        old.execute(history.MIGRATIONS[0])
        old.execute("PRAGMA user_version = 1")
        old.execute("INSERT INTO samples (ts, battery, percent) VALUES (?, 'BAT0', 5)", (NOW,))
        old.commit()
        old.close()
        db = self.database()
        self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], len(history.MIGRATIONS))
        self.assertEqual(history.rows(db, 0)[0]["percent"], 5)

    def test_newer_database_is_left_alone(self):
        history.path().parent.mkdir(parents=True)
        new = sqlite3.connect(history.path())
        new.execute("PRAGMA user_version = 99")
        new.close()
        code, _, err = self.run_cli("history", "--json")
        self.assertEqual(code, sysfs.EXIT_FAILED)
        self.assertIn("newer version", err)

    def test_two_writers(self):
        first, second = self.database(), self.database()
        history.record(first, NOW, [reading()], False, self.config)
        history.record(second, NOW + 1, [reading(49)], False, self.config)
        self.assertEqual(len(history.rows(first, 0)), 2)

    def test_monitor_history_and_export_commands(self):
        self.assertEqual(self.run_cli("monitor")[0], 0)
        data = json.loads(self.run_cli("history", "--json")[1])
        self.assertEqual(data["samples"], 1)
        csv = self.run_cli("export", "csv")[1].splitlines()
        self.assertEqual((csv[0].split(",")[:3], len(csv)), (["ts", "battery", "percent"], 2))
        self.assertEqual(len(json.loads(self.run_cli("export", "json")[1])["samples"]), 1)
        self.assertEqual(self.run_cli("clear-history")[0], 0)
        self.assertFalse(history.path().exists())


class Notifications(User):
    def run_events(self, sequence, **overrides):
        config = {**self.config, **overrides}
        state, out = {}, []
        for when, sample, change in sequence:
            kinds, state = events.evaluate(state, sample, change, config, when)
            out.append(kinds)
        return out

    def test_low_is_sent_once_per_crossing_and_cooldown(self):
        steps = [(0, reading(25), None), (60, reading(20), None), (120, reading(19), None),
                 (180, reading(30), None), (240, reading(18), None),
                 (4000, reading(30), None), (4060, reading(18), None)]
        self.assertEqual(self.run_events(steps),
                         [[], ["low"], [], [], [], [], ["low"]])

    def test_charging_changes_and_first_run(self):
        steps = [(0, reading(50, "Charging"), None), (60, reading(51, "Full"), None),
                 (9000, reading(51, "Charging"), None)]
        self.assertEqual(self.run_events(steps),
                         [[], ["charging_stopped"], ["charging_started"]])

    def test_verification_changes(self):
        pending = {"verification": "pending_restart"}
        done = {"verification": "confirmed"}
        steps = [(0, reading(), pending), (60, reading(), pending), (120, reading(), done)]
        self.assertEqual(self.run_events(steps), [["reboot_required"], [], ["verified"]])
        self.assertEqual(self.run_events(steps, notify_profile=False), [[], [], []])

    def test_nothing_is_sent_unless_enabled(self):
        with mock.patch.object(events, "send") as send:
            events.process(reading(5), None, self.config, NOW)
            send.assert_not_called()
            events.process(reading(5), None, {**self.config, "notifications": True}, NOW)
            send.assert_called_once()

    def test_messages_do_not_claim_a_limit(self):
        self.assertIn("does not stop charging", events.MESSAGES["high"][2])


class Settings(User):
    def test_defaults_validation_and_reset(self):
        self.assertFalse(userdata.load()["notifications"])
        self.assertEqual(self.run_cli("config", "set", "interval_seconds", "120")[0], 0)
        self.assertEqual(userdata.load()["interval_seconds"], 120)
        for key, value in (("interval_seconds", "1"), ("interval_seconds", "x"),
                           ("language", "fr"), ("notifications", "yes")):
            self.assertEqual(self.run_cli("config", "set", key, value)[0], sysfs.EXIT_FAILED)
        self.assertEqual(self.run_cli("config", "reset")[0], 0)
        self.assertEqual(userdata.load()["interval_seconds"], 60)

    def test_damaged_settings_fall_back_to_defaults(self):
        userdata.config_dir().mkdir(parents=True)
        for content in ("{", "[]", '{"interval_seconds": "soon", "retention_days": -1}'):
            (userdata.config_dir() / "config.json").write_text(content)
            self.assertEqual(userdata.load(), self.config)

    def test_root_never_touches_user_files(self):
        with mock.patch.object(os, "geteuid", return_value=0):
            for argv in (("monitor",), ("history",), ("export", "csv"), ("clear-history",),
                         ("config", "set", "language", "ar"), ("config", "reset"),
                         ("monitoring", "on")):
                self.assertEqual(self.run_cli(*argv)[0], sysfs.EXIT_PERMISSION, argv)
        self.assertFalse((self.root / "data").exists())

    def test_timer_is_created_and_removed_on_request(self):
        self.assertFalse(service.enabled())
        with mock.patch.object(service, "_systemctl") as systemctl, \
             mock.patch.object(sys, "argv", ["/usr/libexec/hp-battery-control"]):
            self.assertEqual(self.run_cli("monitoring", "on")[1].strip(), "on")
            unit = (service.units_dir() / "hp-battery-control.service").read_text()
            self.assertIn('ExecStart="/usr/libexec/hp-battery-control" monitor', unit)
            self.run_cli("config", "set", "interval_seconds", "300")
            timer = (service.units_dir() / "hp-battery-control.timer").read_text()
            self.assertIn("OnUnitActiveSec=300", timer)
            self.assertEqual(self.run_cli("monitoring", "off")[1].strip(), "off")
            self.assertTrue(systemctl.called)
        self.assertEqual(list(service.units_dir().glob("hp-*")), [])


class Capabilities(User):
    def state(self):
        return system.states()["profile_write"]

    def test_states(self):
        self.assertEqual(self.state(), "requires_authorization")
        self.release.return_value = "6.14.0-arch1"
        self.assertEqual(self.state(), "blocked_for_safety")
        self.release.return_value = "7.0.0-56-generic"
        attribute = firmware.attributes() / firmware.ATTRIBUTE / "current_value"
        attribute.chmod(0o444)
        self.assertEqual(self.state(), "read_only")
        attribute.unlink()
        self.assertEqual(self.state(), "unknown")
        self.firmware(AUTOMATIC, ["Other"])
        self.assertEqual(self.state(), "unsupported")

    def test_pending_verification(self):
        self.run_cli("profile", "health")
        self.assertEqual(system.states()["verification"], "pending_verification")

    def test_other_distributions_can_monitor_but_not_write(self):
        (sysfs.PROC / "version_signature").unlink()
        self.patch(sysfs, "ETC", self.root / "etc")
        for name, release in (("Debian GNU/Linux 13", "6.12.48+deb13-amd64"),
                              ("Arch Linux", "6.17.1-arch1-1"),
                              ("Fedora Linux 43", "6.17.4-300.fc43.x86_64"),
                              ("openSUSE Tumbleweed", "6.17.3-1-default")):
            with self.subTest(name):
                self.files(sysfs.ETC, {"os-release": f'ID=x\nPRETTY_NAME="{name}"'})
                self.release.return_value = release
                self.assertEqual(system.distribution(), name)
                self.assertEqual(self.run_cli("status")[0], 0)
                self.assertEqual(self.run_cli("profile", "health")[0], sysfs.EXIT_UNSUPPORTED)
        self.assertEqual(firmware.current(), AUTOMATIC)

    def test_diagnostics_hold_nothing_identifying(self):
        self.files(sysfs.SYSFS / "class/power_supply/BAT0", {"serial_number": "SECRET-123"})
        self.files(sysfs.SYSFS / "class/dmi/id",
                   {"product_serial": "SECRET-456", "product_name": "EliteBook"})
        out = self.run_cli("diagnostics", "--json")[1]
        self.assertNotIn("SECRET", out)
        self.assertNotIn(str(self.root), out)
        self.assertNotIn(os.environ.get("USER", "no-user-set"), out)
        self.assertEqual(json.loads(out)["device"]["product"], "EliteBook")


if __name__ == "__main__":
    unittest.main()
