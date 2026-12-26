# Changelog

Tags are `vN`; `v1.1` is reserved for the security-only patch.

## 2.0.0 (2026-12-26, tag `v2`)

Released as source only. The firmware write path has not been tested on real hardware.

### Security
- Writes only on kernels verified to carry the fix for CVE-2026-138829.
- Root never imports or writes from user-writable code.
- One operation at a time; the original value is saved atomically and checked.
- Dedicated polkit action.
- The release workflow creates drafts only.

### Added
- Redesigned window: overview, profiles, history, diagnostics, settings; English and Arabic.
- Optional background history, statistics, export and notifications.
- Panel and system tray view.
- `diagnostics`, `history`, `export`, `config`, `monitoring` commands.
- Debian package build; Arch and RPM recipes (untested).

### Changed
- `sudo ./battery-control` from a checkout is refused; use the installed copy.
- Code moved into the `batterycontrol` package.

## v1.1 (patch prepared, unreleased)

`docs/security/v1.1-security.patch`: the security fixes alone, on top of `v1`.

## v1

Command line tool and first window.
