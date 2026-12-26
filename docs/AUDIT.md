# Audit: core reliability and security

Date: 2026-12-26. Scope: every file in the repository at commit `d5025ed`. No firmware write was made.

## Findings and fixes

| # | Severity | Finding | Fix |
|---|---|---|---|
| 1 | High | The kernel guard treated every kernel except Ubuntu `7.0.0-<45` as safe, including ones never checked. | Allowlist of verified kernels; everything else is refused. |
| 2 | High | The guard let an unfixed kernel write when a BIOS password was set. The driver still overflows if the password has not been supplied to it. | Password state no longer unblocks a write. |
| 3 | High | The README had users run the user-writable checkout with `sudo`. | As root, writes are refused from user-writable code; docs use the installed copy. |
| 4 | Medium | `collect-root-diagnostics.sh` ran as root and created files in a user-writable folder. | It runs as the user and uses `sudo` only for reads. |
| 5 | Medium | No lock: two operations could interleave saving, writing and restoring. | Exclusive `flock`, owner-only lock file, symlinks not followed. |
| 6 | Medium | If the current value could not be read, a write went ahead with nothing to restore. | Refused unless the current value is known and restorable. |
| 7 | Medium | The saved original was written non-atomically; an empty or damaged file blocked both restore and re-saving. | Atomic replace; damaged content is detected and reported, and replaced before the next change. |
| 8 | Medium | The read-back was described as verifying the firmware, but it reads the driver's cache. | Documented; `last_change` re-checks after a restart. |
| 9 | Low | Restore wrote whatever the state file held. | Only known profile values. |
| 10 | Low | A failed write could delete the saved original even if the value had changed. | Kept unless the value is certainly unchanged. |
| 11 | Low | Only `BAT*` and the first battery were considered; `energy_*` batteries showed no health or power. | Batteries are found by type, peripherals skipped, all listed; both unit families. |
| 12 | Low | One value string per profile was assumed; the window offered profiles the firmware might lack. | Profiles detected from `possible_values`; unavailable ones are disabled. |
| 13 | Low | Unknown AC state showed as "on battery"; a missing capacity broke the icon; a status error stayed on screen after recovery. | Handled in the applet. |
| 14 | Low | `--json` errors were plain text only. | Also a JSON error object. |
| 15 | Low | CI used a tag-pinned checkout action on a deprecated Node version, kept its credentials, and did not check QML or lint the shell. | Pinned by commit (v5), no persisted credentials, ShellCheck and QML syntax steps. |

Checked and kept: the applet builds `pkexec` commands from fixed strings only; the installed helper is root-owned and starts with `python3 -I`; environment overrides are ignored for root; the restart button opens KDE's confirmation screen.

## Behaviour changes

- `sudo ./battery-control profile|restore` from a checkout is now refused.
- Writes are refused on any kernel outside the allowlist. Owners of other distributions lose the ability to write until their kernel is verified.
- The package is installed to `/usr/local/lib/hp-battery-control`; reinstall with `sh install.sh`.
- Commands, existing JSON keys and exit codes 0 to 4 are unchanged.

## Phase 1.1 findings (validation)

| # | Severity | Finding | Fix |
|---|---|---|---|
| 16 | High | A checkout run as root imported user-writable modules before any check. | The entry script checks ownership of itself, the package and its parents before importing. |
| 17 | Medium | The kernel allowlist trusted the release string alone. | `/proc/version_signature` from Ubuntu must match the same ABI. |
| 18 | Low | `pkexec` showed a generic prompt. | A polkit action for the installed helper, `auth_admin` with nothing retained. |

**Kernel vulnerability:** [CVE-2026-138829](https://www.cve.org/CVERecord?id=CVE-2026-138829). `hp_calculate_security_buffer()` returns 4 bytes for an empty password while `hp_populate_security_buffer()` writes 20. Introduced in 6.6; fixed upstream in 6.6.163, 6.12.117, 6.18.63, 7.3.4 and 7.4 (mainline `540b8ae192af`), and in Ubuntu 7.0.0-45.45 (package changelog; the 7.0.0-44 and -56 modules were disassembled). The allowlist is deliberately narrower than the upstream list: a release string from another vendor does not prove the fix.

**Found by the new tests:** a notification never sent before could be suppressed by the cooldown at small clock values; clicking a checkbox, list or radio button detached it from the stored setting. Both fixed.

**Passwords:** the tool reads only `is_enabled`; a test checks that a stored password never appears in output or state.

## Remaining limitations

- The guard against user-writable code cannot stop someone who can already edit that code.
- `install.sh` installs whatever is in the checkout: review it first.
- The kernel allowlist can be fooled by someone who builds their own kernel to imitate Ubuntu.
- Installed on the EliteBook on 2026-12-26: files are `root:root` with modes 755/644, polkit lists the action with `auth_admin`, and the window opens without QML errors. The password dialog, a write through `pkexec` and the systemd timer have not been exercised.
- Opening it there showed a layout recursion warning in the information rows that the offscreen tests had not caught; fixed, and the tests now fail on it.
- ShellCheck, pyflakes, `qmlformat` and CodeQL run only in CI, which has not run these changes.
- Window tests do not cover mouse or keyboard navigation, screen readers, or the compact panel icon.
- `v1` stays public and affected until a fixed release is published.
- Charging behaviour and persistence of the health profile are unverified.
