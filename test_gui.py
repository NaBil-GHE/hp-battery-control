"""Run the real window offscreen against the real backend and a fake firmware.

pkexec and the restart screen are replaced by stubs, HOME and D-Bus are private.
Skipped where Plasma is not installed. Set GUI_SHOTS=dir to keep screenshots.
"""

import os
import shutil
import signal
import subprocess
import sys
import threading
import unittest

sys.dont_write_bytecode = True

from batterycontrol import firmware  # noqa: E402
from test_battery_control import AUTOMATIC, REPO, Fake  # noqa: E402

HOST = shutil.which("plasmawindowed")
DBUS = shutil.which("dbus-run-session")

HELPER = '''#!%(python)s -B
import os, sys
from pathlib import Path
sys.path.insert(0, %(repo)r)
from batterycontrol import cli, safety, sysfs
sysfs.PROC = Path(%(proc)r)
safety.kernel_release = lambda: Path(%(release)r).read_text().strip()
with open(%(log)r, "a") as log:
    log.write(" ".join(sys.argv[1:]) + "\\n")
sys.exit(cli.main())
'''

# Runs inside the window: waits for each condition, acts, and reports.
DRIVER = '''
        Timer {
            id: driver
            property int step: 0
            property int waited: 0
            readonly property var view: loader.item
            function find(item, name) {
                if (item.objectName === name) return item
                for (const child of item.children) {
                    const found = find(child, name)
                    if (found) return found
                }
                return null
            }
            readonly property var steps: [ %(steps)s ]
            interval: 200; running: true; repeat: true
            onTriggered: {
                if (step >= steps.length) { console.log("GUI-DONE"); stop(); return }
                let ok = false
                try { ok = steps[step]() } catch (e) { console.log("GUI-EXCEPTION", e) }
                if (ok) { console.log("GUI-OK", step); step++; waited = 0 }
                else if (++waited > 40) { console.log("GUI-FAIL", step, backend.message, backend.statusError); stop() }
            }
        }
'''


@unittest.skipUnless(HOST and DBUS, "needs plasmawindowed and dbus-run-session")
class Window(Fake):
    def setUp(self):
        super().setUp()
        self.release_file = self.root / "release"
        self.release_file.write_text("7.0.0-56-generic\n")
        self.log = self.root / "calls"
        self.deny = self.root / "deny"
        self.helper = self.script("helper", HELPER % {
            "python": sys.executable, "repo": str(REPO), "proc": str(self.root / "proc"),
            "release": str(self.release_file), "log": str(self.log)})
        self.authorizer = self.script("authorize", f'#!/bin/sh\n[ -f "{self.deny}" ] && '
                                      f'exit "$(cat "{self.deny}")"\nexec "$@"\n')

    def script(self, name, text):
        path = self.root / name
        path.write_text(text)
        path.chmod(0o755)
        return path

    def drive(self, *steps):
        data = self.root / "home/.local/share"
        target = data / "plasma/plasmoids/nabil.ember.battery"
        shutil.copytree(REPO / "app", target, dirs_exist_ok=True)
        backend = target / "contents/ui/Backend.qml"
        text = backend.read_text()
        for old, new in (('"/usr/local/libexec/hp-battery-control"', f'"{self.helper}"'),
                         ('"pkexec"', f'"{self.authorizer}"'),
                         ('"qdbus6 org.kde.LogoutPrompt /LogoutPrompt org.kde.LogoutPrompt.promptReboot"',
                          f'"touch {self.root}/rebooted"'),
                         ('"plasmawindowed nabil.ember.battery"', f'"touch {self.root}/opened"')):
            self.assertIn(old, text)
            text = text.replace(old, new)
        backend.write_text(text)
        main = target / "contents/ui/main.qml"
        text = main.read_text()
        marker = "        Loader {\n            id: loader"
        self.assertIn(marker, text)
        main.write_text(text.replace(marker, DRIVER % {"steps": ",\n".join(steps)} + marker))

        scheme = os.environ.get("GUI_SCHEME")  # e.g. a .colors file, for screenshots
        theme = {"QT_QPA_PLATFORMTHEME": "kde", "XDG_CURRENT_DESKTOP": "KDE"} if scheme else {}
        if scheme:
            (self.root / "home/.config").mkdir(parents=True, exist_ok=True)
            shutil.copy(scheme, self.root / "home/.config/kdeglobals")
        env = {"PATH": os.environ["PATH"], "HOME": str(self.root / "home"),
               "XDG_DATA_HOME": str(data), "XDG_RUNTIME_DIR": str(self.root),
               "QT_QPA_PLATFORM": "offscreen", "LANG": "en_US.UTF-8",
               "QT_LOGGING_RULES": "qml.debug=true;js.debug=true",
               "QT_FORCE_STDERR_LOGGING": "1",
               "BATTERY_CONTROL_SYSFS": str(self.root / "sys"),
               "BATTERY_CONTROL_STATE": str(self.root / "state")}
        env.update(theme)
        process = subprocess.Popen([DBUS, "--", HOST, "nabil.ember.battery"], env=env,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   text=True, start_new_session=True)
        output = []
        stop = lambda: os.killpg(process.pid, signal.SIGTERM)
        watchdog = threading.Timer(60, stop)
        watchdog.start()
        try:
            for line in process.stdout:
                output.append(line)
                if "GUI-DONE" in line or "GUI-FAIL" in line:
                    break
        finally:
            watchdog.cancel()
            if process.poll() is None:
                stop()
            process.wait(10)
            process.stdout.close()
        text = "".join(output)
        self.assertIn("GUI-DONE", text, text)
        self.assertNotIn("GUI-EXCEPTION", text, text)
        errors = [line for line in output if str(target) in line
                  and any(w in line for w in ("Error", "Unable", "Binding loop", "not defined", "recursive rearrange"))]
        self.assertEqual(errors, [])
        return text

    def calls(self):
        return self.log.read_text().splitlines() if self.log.exists() else []

    def shot(self, name, tab):
        directory = os.environ.get("GUI_SHOTS")
        if not directory:
            return []
        return [f"() => {{ view.currentIndex = {tab}; return true }}",
                "() => waited > 6",
                "() => view.grabToImage(r => console.log('SHOT', r.saveToFile("
                f"'{directory}/{name}.png'))) || true",
                "() => waited > 3"]

    def test_apply_restore_and_restart(self):
        self.drive(
            "() => backend.info !== null && backend.config !== null",
            *self.shot("overview", 0), *self.shot("profiles", 1),
            *self.shot("diagnostics", 3), *self.shot("settings", 4),
            "() => { view.currentIndex = 1; backend.apply('health'); return true }",
            "() => backend.messageKind === 'positive' && backend.info.profile === 'health'",
            "() => backend.info.last_change.verification === 'pending_restart' && backend.info.restorable",
            "() => { backend.reboot(); backend.restore(); return true }",
            "() => !backend.busy && backend.info.profile === 'automatic' && !backend.info.restorable")
        self.assertEqual(firmware.current(), AUTOMATIC)
        self.assertTrue((self.root / "rebooted").exists())
        self.assertIn("profile health", self.calls())
        self.assertIn("restore", self.calls())

    def test_controls_follow_the_stored_values(self):
        self.drive(
            "() => backend.config !== null && backend.info !== null",
            "() => { view.currentIndex = 4; return true }",
            "() => waited > 3",
            "() => { find(view, 'notifications').click(); return true }",
            "() => backend.config.notifications && find(view, 'notifications').checked",
            "() => { backend.resetConfig(); return true }",
            "() => !backend.config.notifications && !find(view, 'notifications').checked",
            "() => { view.currentIndex = 1; return true }",
            "() => waited > 3",
            "() => { find(view, 'health').click(); return true }",
            "() => find(view, 'health').checked && !find(view, 'automatic').checked",
            "() => { find(view, 'automatic').click(); return true }",
            "() => find(view, 'automatic').checked && !find(view, 'health').checked")
        self.assertEqual(firmware.current(), AUTOMATIC)

    def test_panel_view(self):
        self.drive(
            "() => backend.info !== null",
            "() => { loader.sourceComponent = panel; return true }",
            "() => waited > 3",
            *self.shot_panel(),
            "() => { loader.item.backend.openApp(); return true }",
            "() => waited > 3")
        self.assertTrue((self.root / "opened").exists())

    def shot_panel(self):
        directory = os.environ.get("GUI_SHOTS")
        return [f"() => view.grabToImage(r => console.log('SHOT', r.saveToFile('{directory}/panel.png'))) || true",
                "() => waited > 3"] if directory else []

    def test_cancelled_and_failed_authorization(self):
        self.deny.write_text("126")
        self.drive(
            "() => backend.info !== null",
            "() => { backend.apply('health'); return true }",
            "() => !backend.busy && backend.messageKind === 'info' && backend.message.indexOf('not authorized') >= 0",
            "() => { backend.apply('not a profile; reboot'); return !backend.busy }")
        self.assertEqual(firmware.current(), AUTOMATIC)
        self.assertNotIn("profile health", self.calls())
        self.deny.write_text("1")
        self.drive(
            "() => backend.info !== null",
            "() => { backend.apply('health'); return true }",
            "() => !backend.busy && backend.messageKind === 'error'",
            "() => waited > 3")
        self.assertIn("notify-failure", self.calls())

    def test_blocked_kernel(self):
        self.release_file.write_text("7.0.0-44-generic\n")
        self.drive(
            "() => backend.info !== null && backend.info.write_blocked",
            "() => { view.currentIndex = 1; backend.apply('health'); return true }",
            "() => !backend.busy && backend.messageKind === 'error'")
        self.assertEqual(firmware.current(), AUTOMATIC)

    def test_unsupported_hardware(self):
        shutil.rmtree(firmware.attributes())
        self.drive("() => backend.info !== null && backend.info.available_profiles.length === 0",
                   "() => { view.currentIndex = 1; return true }",
                   "() => { view.currentIndex = 3; return true }",
                   "() => backend.diagnostics !== null && backend.diagnostics.states.profile_write === 'unsupported'")

    def test_no_battery_shows_the_reason_and_recovers(self):
        battery = self.root / "sys/class/power_supply/BAT0"
        hidden = self.root / "BAT0"
        battery.rename(hidden)
        self.drive("() => backend.statusError.indexOf('no battery') >= 0 && backend.info === null",
                   f"() => {{ backend.run('mv {hidden} {battery}'); return true }}",
                   "() => { if (waited % 5 === 0) backend.refresh(); return backend.info !== null "
                   "&& backend.statusError === '' }")

    def test_history_settings_and_export(self):
        self.drive(
            "() => backend.config !== null",
            "() => { backend.run(backend.helper + ' monitor'); return true }",
            "() => waited > 5",
            "() => { view.currentIndex = 2; return true }",
            "() => backend.past !== null && backend.past.samples >= 1",
            *self.shot("history", 2),
            "() => { backend.setConfig('retention_days', 7); return true }",
            "() => backend.config.retention_days === 7",
            "() => { backend.setConfig('language', 'ar'); return true }",
            "() => backend.arabic",
            *self.shot("profiles-ar", 1),
            "() => { backend.exportData('csv'); return true }",
            "() => backend.message !== ''",
            "() => { backend.resetConfig(); return true }",
            "() => backend.config.retention_days === 30 && !backend.arabic")
        exported = list((self.root / "home").glob("battery-history-*.csv"))
        self.assertEqual(len(exported), 1)
        self.assertIn("BAT0", exported[0].read_text())


if __name__ == "__main__":
    unittest.main()
