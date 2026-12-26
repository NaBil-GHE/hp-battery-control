# Testing

## Automated

```bash
python3 -m unittest test_battery_control test_features test_install test_gui
```

Fake sysfs and throwaway directories only. `test_gui` needs Plasma and `dbus-run-session`; it runs the real window offscreen with `pkexec` and restart replaced by stubs, and is skipped in CI. `GUI_SHOTS=dir` keeps screenshots; add `GUI_SCHEME=/usr/share/color-schemes/BreezeDark.colors` for dark.

## Manual hardware checklist (owner, EliteBook 840 G8)

These change firmware. Only the owner runs them.

**Before**
1. Save your work. Know how to enter BIOS setup (F10).
2. `sh install.sh`, then `/usr/local/libexec/hp-battery-control diagnostics --json > before.json`. Check: `profile_write` is `requires_authorization`, three profiles listed, no write block reason.
3. Note the current firmware value.

**Window**
4. Open Battery Control. Check each tab, keyboard navigation (Tab, arrows, Space), Arabic and English.
5. Profiles: choose health, Apply, **cancel** the password. Expect "not authorized" and no change.
6. Settings: turn monitoring and notifications on; after ten minutes, History has data. Add the tray entry.

**Change and verify**
7. Apply health and enter the password. Expect "waiting for a restart".
8. Restart. Open the window: Verification must say "Still set after restart". Confirm in F10, Advanced, Power Management Options.
9. Charging: start below 70 % with AC connected and leave it for at least two hours of charging time. Record the level where it stops (`export csv`). Repeat on another day.
10. Only if step 9 shows a repeatable stop may any limit be described as observed, with the number you saw.

**Restore**
11. Press "Restore original", enter the password, restart, and confirm the value in F10.

**Recovery**
- Restore fails: set "Battery Health Manager" back in F10.
- Kernel errors: `journalctl -k | grep -Ei 'hp_bioscfg|BUG'`, then restart.
- Saved value damaged: set it in F10, then delete `/var/lib/battery-control/original-profile`.

## Packaging checks still needed

Install, upgrade and remove the `.deb` in a disposable Plasma 6 virtual machine; check `ls -l /usr/libexec/hp-battery-control` is `root root -rwxr-xr-x` and that the password dialog shows the custom message. Build the PKGBUILD and RPM spec.
