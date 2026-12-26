"""Installation in throwaway directories: staged layout, install, upgrade, removal.

sudo, kpackagetool6 and friends are stubs, so nothing outside the temporary
directory changes. Real root ownership cannot be checked this way.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.dont_write_bytecode = True

from batterycontrol import __version__  # noqa: E402

REPO = Path(__file__).resolve().parent
HELPER = "usr/libexec/hp-battery-control"


def files(root):
    return {str(p.relative_to(root)): p.stat().st_mode & 0o777
            for p in root.rglob("*") if p.is_file()}


class Staged(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def stage(self, **env):
        return subprocess.run(["sh", str(REPO / "install.sh"), "--stage"], capture_output=True,
                              text=True, env={**os.environ, **env})

    def test_layout_modes_and_paths(self):
        done = self.stage(DESTDIR=str(self.root))
        self.assertEqual(done.returncode, 0, done.stderr)
        installed = files(self.root)
        self.assertEqual(installed.pop(HELPER), 0o755)
        self.assertEqual(set(installed.values()), {0o644})
        self.assertIn("usr/lib/hp-battery-control/batterycontrol/cli.py", installed)
        backend = self.root / "usr/share/plasma/plasmoids/nabil.ember.battery/contents/ui/Backend.qml"
        self.assertIn('"/usr/libexec/hp-battery-control"', backend.read_text())
        policy = next(self.root.glob("usr/share/polkit-1/actions/*.policy"))
        action = ET.parse(policy).getroot().find("action")
        self.assertEqual(action.find("annotate").text, "/usr/libexec/hp-battery-control")
        self.assertEqual({e.text for e in action.find("defaults")}, {"auth_admin"})

    def test_staging_twice_is_the_same_and_drops_stale_modules(self):
        self.stage(DESTDIR=str(self.root))
        first = files(self.root)
        (self.root / "usr/lib/hp-battery-control/batterycontrol/stale.py").write_text("")
        self.stage(DESTDIR=str(self.root))
        self.assertEqual(files(self.root), first)

    def test_stage_needs_a_destination(self):
        self.assertEqual(self.stage(DESTDIR="").returncode, 2)

    def test_staged_program_runs(self):
        self.stage(DESTDIR=str(self.root))
        done = subprocess.run([sys.executable, "-I", str(self.root / HELPER), "--version"],
                              capture_output=True, text=True)
        self.assertEqual(done.stdout.strip(), __version__, done.stderr)

    def test_versions_agree(self):
        metadata = json.loads((REPO / "app/metadata.json").read_text())
        self.assertEqual(metadata["KPlugin"]["Version"], __version__)
        for recipe, key in (("arch/PKGBUILD", "pkgver="), ("rpm/hp-battery-control.spec", "Version:")):
            line = next(l for l in (REPO / "packaging" / recipe).read_text().splitlines()
                        if l.startswith(key))
            self.assertEqual(line.split(key)[1].strip(), __version__, recipe)

    @unittest.skipUnless(shutil.which("dpkg-deb"), "needs dpkg-deb")
    def test_deb_builds_with_root_owned_files(self):
        source = self.root / "src"
        shutil.copytree(REPO, source, ignore=shutil.ignore_patterns(".git", "dist", "diag"))
        done = subprocess.run(["sh", str(source / "packaging/debian/build.sh")],
                              capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        package = next((source / "dist").glob("*.deb"))
        listing = subprocess.run(["dpkg-deb", "-c", str(package)], capture_output=True,
                                 text=True, check=True).stdout.splitlines()
        self.assertTrue(all(line.split()[1] == "root/root" for line in listing), listing)
        self.assertTrue(any(line.endswith("./" + HELPER) and line.startswith("-rwxr-xr-x")
                            for line in listing))


class SourceInstall(unittest.TestCase):
    """The real install/remove flow with system paths redirected by a fake sudo."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.system, self.home, bin_ = self.root / "system", self.root / "home", self.root / "bin"
        bin_.mkdir()
        self.log = self.root / "sudo.log"
        # Prefix every absolute system destination; drop ownership flags.
        self.stub(bin_ / "sudo", f'''#!{sys.executable}
import os, sys
args = sys.argv[1:]
open({str(self.log)!r}, "a").write(" ".join(args) + "\\n")
if args[0] == "install":
    args = [a for i, a in enumerate(args) if a not in ("-o", "-g") and args[i - 1] not in ("-o", "-g")]
    args[-1] = {str(self.system)!r} + args[-1]
else:
    args = [a if a.startswith("-") or not a.startswith("/") else {str(self.system)!r} + a
            for a in args]
os.execvp(args[0], args)
''')
        for name in ("kpackagetool6", "plasmawindowed", "pkexec", "notify-send"):
            self.stub(bin_ / name, "#!/bin/sh\n[ \"$3\" != -s ]\n")
        self.env = {"PATH": f"{bin_}:{os.environ['PATH']}", "HOME": str(self.home)}

    def stub(self, path, text):
        path.write_text(text)
        path.chmod(0o755)

    def run_script(self, *args):
        done = subprocess.run(["sh", str(REPO / "install.sh"), *args], capture_output=True,
                              text=True, env=self.env)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done

    def test_install_reinstall_remove(self):
        self.run_script()
        first = files(self.system)
        self.assertEqual(first["usr/local/libexec/hp-battery-control"], 0o755)
        desktop = self.home / ".local/share/applications/nabil.ember.battery.desktop"
        self.assertTrue(desktop.exists())
        self.run_script()
        self.assertEqual(files(self.system), first)
        keep = self.home / ".local/share/hp-battery-control/history.db"
        keep.parent.mkdir(parents=True)
        keep.write_text("data")
        self.run_script("--remove")
        self.assertEqual(files(self.system), {})
        self.assertFalse(desktop.exists())
        self.assertTrue(keep.exists())
        self.assertNotIn("/var/lib", self.log.read_text())

    def test_upgrade_from_v1_keeps_arabic(self):
        old = self.home / ".local/share/plasma/plasmoids/nabil.ember.battery/contents/ui"
        old.mkdir(parents=True)
        (old / "main.qml").write_text("// v1")
        self.run_script()
        config = self.home / ".config/hp-battery-control/config.json"
        self.assertEqual(json.loads(config.read_text()), {"language": "ar"})

    def test_fresh_install_leaves_language_automatic(self):
        self.run_script()
        self.assertFalse((self.home / ".config/hp-battery-control").exists())


if __name__ == "__main__":
    unittest.main()
