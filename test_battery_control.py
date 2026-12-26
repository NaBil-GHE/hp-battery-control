"""Tests against a fake sysfs tree. Nothing here touches real hardware."""

import errno
import importlib.machinery
import importlib.util
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest import mock

_path = str(Path(__file__).with_name("battery-control"))
_loader = importlib.machinery.SourceFileLoader("battery_control", _path)
bc = importlib.util.module_from_spec(importlib.util.spec_from_loader("battery_control", _loader))
_loader.exec_module(bc)


class Fake(unittest.TestCase):
    def setUp(self):
        patch = mock.patch.object(bc, "kernel_release", return_value="7.0.0-56-generic")
        self.release = patch.start()
        self.addCleanup(patch.stop)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        bc.SYSFS, bc.STATE = root / "sys", root / "state"
        bat = bc.SYSFS / "class/power_supply/BAT0"
        bhm = bc.attributes() / bc.BHM
        bat.mkdir(parents=True)
        bhm.mkdir(parents=True)
        for name, value in {"status": "Charging", "voltage_now": "12515000",
                            "current_now": "1944000", "charge_now": "2303000",
                            "charge_full": "3017000", "charge_full_design": "4590000"}.items():
            (bat / name).write_text(value + "\n")
        (bhm / "current_value").write_text(bc.PROFILES["automatic"] + "\n")
        (bhm / "possible_values").write_text(";".join(bc.PROFILES.values()) + "\n")

    def run_cli(self, *argv):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = bc.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_status_math(self):
        data = bc.status()
        self.assertEqual(data["battery_power_w"], 24.33)
        self.assertEqual(data["health_percent"], 65.7)
        self.assertEqual(data["profile"], "automatic")

    def test_status_tells_the_window_what_is_possible(self):
        self.assertFalse(bc.status()["restorable"])
        self.assertFalse(bc.status()["write_blocked"])
        self.run_cli("profile", "health")
        self.assertTrue(bc.status()["restorable"])
        self.release.return_value = "7.0.0-44-generic"
        self.assertTrue(bc.status()["write_blocked"])

    def test_unsupported(self):
        for argv in (("bypass", "on"), ("bypass", "off"), ("limit", "80")):
            self.assertEqual(self.run_cli(*argv)[0], bc.EXIT_UNSUPPORTED)

    def test_profile_then_restore(self):
        self.assertEqual(self.run_cli("profile", "health")[0], 0)
        self.assertEqual(bc.attribute(bc.BHM), bc.PROFILES["health"])
        self.assertEqual(self.run_cli("profile", "capacity")[0], 0)
        self.assertEqual(self.run_cli("restore")[0], 0)
        self.assertEqual(bc.attribute(bc.BHM), bc.PROFILES["automatic"])

    def test_bios_rejection_leaves_no_saved_state(self):
        with mock.patch.object(os, "write", side_effect=OSError(errno.EINVAL, "Invalid argument")), \
             mock.patch.object(os, "O_TRUNC", 0):
            code, _, err = self.run_cli("profile", "health")
        self.assertEqual(code, bc.EXIT_FAILED)
        self.assertIn("BIOS rejected", err)
        self.assertEqual(bc.attribute(bc.BHM), bc.PROFILES["automatic"])
        self.assertFalse((bc.STATE / "original-profile").exists())

    def test_buggy_kernel_is_never_written(self):
        self.release.return_value = "7.0.0-44-generic"
        with mock.patch.object(os, "write") as write:
            code, _, err = self.run_cli("profile", "health")
        self.assertEqual(code, bc.EXIT_UNSUPPORTED)
        self.assertIn("heap", err)
        write.assert_not_called()
        self.assertFalse((bc.STATE / "original-profile").exists())


if __name__ == "__main__":
    unittest.main()
