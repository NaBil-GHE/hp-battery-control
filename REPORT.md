# HP EliteBook 840 G8: battery charging control on Linux

Date: 2026-12-26. The diagnostics were unprivileged and read-only. Afterwards the owner applied the health profile with `sudo` and then restored it, so the original setting is in place.

## Short answer

| Capability | State on this machine |
|---|---|
| True Bypass Charging | **Not supported.** No Linux interface exposes it and no HP document found describes it for this model. |
| Charge inhibition (stop charging on demand) | **Not available now.** Newer upstream `hp-wmi` offers it for a few other HP boards; board 880D is not one, and whether its firmware implements it is unknown. |
| Custom start/stop thresholds | **Not available.** No standard or firmware attribute exposes them. |
| Firmware health limit (Battery Health Manager) | **Available in the firmware** (F10 setup). Writing it from Linux failed on 7.0.0-44 because of a kernel bug. **The write and the rollback both work on 7.0.0-56.** Its effect on charging is not yet tested. |

## Hardware and firmware

- HP EliteBook 840 G8, product version SBKPFV3, board 880D
- BIOS T76 01.24.02 (05/04/2026), EC 48.87
- Ubuntu 26.04.1; investigated on 7.0.0-44-generic, then retested on 7.0.0-56-generic
- Secure Boot on, kernel lockdown `integrity`
- No BIOS Setup password, no Power-On password, Secure Platform Management not provisioned
- Battery: 4590 mAh design, 3017 mAh full (**65.7 %** of design), 189 cycles

Relevant `hp-bioscfg` attributes:

| Attribute | Value | Writable | Note |
|---|---|---|---|
| Battery Health Manager | Let HP Manage My Battery Health | yes | the only health limit |
| Fast Charge | Enable | yes | not a charge limit |
| Adaptive Battery Optimizer / Status | Enable / Activated | no | |
| Battery Safety Mode | Disable | no | left alone |
| Disable Battery On Next Boot | Do not disable | no | left alone |
| Power Control | Disable | yes | not tied to charging by any source found |

## Root cause of the failed write

**A heap buffer overflow in `hp_bioscfg`, triggered when no BIOS Setup password is set.**

1. `hp_calculate_security_buffer("")` reserves 4 bytes for the empty password field.
2. `hp_populate_security_buffer("")` writes `<utf-16/>` there anyway, which takes 20 bytes.
3. That overruns the kernel allocation by 16 bytes, and the BIOS receives a truncated request.
4. The BIOS returns code 4, the driver turns it into `EINVAL`, and `tee` shows "Invalid argument".

Evidence:

- Disassembly of the installed 7.0.0-44 module shows the `strlen == 0` early return of 4. The 7.0.0-56 module does not have it.
- Ubuntu changelog, 7.0.0-45.45: "platform/x86: hp-bioscfg: fix 16-byte heap overflow for empty auth token".
- Your kernel log at 14:22:57: `hp_bioscfg: Returned error 0x4`.
- An [upstream report](https://lore.kernel.org/platform-driver-x86/20260402-hp-bioscfg-overflow-v1-1-6985f8c9e67c@code406.com/T/) describes the same symptom, error 0x04 with no admin password.

A second, cosmetic bug: the log says "Invalid command type". The driver reads the result through the wrong error table. In [HP's interface definition](http://h20331.www2.hp.com/Hpsub/downloads/cmi_whitepaper.pdf), `SetBIOSSetting` code 4 is "Failed"; 6 is "Access Denied".

Ruled out: the value string (the driver matches it exactly before calling the BIOS), the trailing newline (stripped), read-only permission (mode 0644), and a missing password (none is set).

**Do not retry the write on 7.0.0-44.** Each attempt corrupts kernel heap memory.

## Result on 7.0.0-56

| Step | Result |
|---|---|
| `sudo battery-control profile health` | succeeded; `current_value` read back `Maximize Battery Health Management` |
| `sudo battery-control restore` | succeeded; `Let HP Manage My Battery Health` again |

`pending_reboot` stayed 0, and no `hp_bioscfg` error was logged after the health write. There was no restart between the two steps, so whether the setting persists across a restart and changes charging is untested.

## Testing the 80 % limit

1. `sudo ./battery-control profile health`
2. Reboot (assumed necessary; not verified).
3. Plug in AC and watch `./battery-control status`.

If Linux still refuses: F10 at power-on, then Advanced > Power Management Options > Battery Health Manager > Maximize Battery Health Management.

### Rollback

```bash
sudo ./battery-control restore
```

Or without the tool:

```bash
echo "Let HP Manage My Battery Health" | sudo tee "/sys/class/firmware-attributes/hp-bioscfg/attributes/Battery Health Manager/current_value"
```

(Only on 7.0.0-45 or newer.) F10 setup also works.

## Measurements

There is no "after" measurement: the health profile was applied only briefly, on battery power and with no restart.

| | AC | Status | Capacity | Current | Voltage | Battery power |
|---|---|---|---|---|---|---|
| Your reading | on | Charging | 79 % | 1.944 A | 12.515 V | 24.3 W into battery |
| This session | off | Discharging | 76 % | 0.62 A | 11.45 V | 7.1 W out of battery |

After enabling the health profile, what to expect and check:

- With AC on and the battery above the cap: `Not charging` or `Full`, current near 0. On a G8 do not expect it to discharge down to 80 %; HP lists that for G9 and newer.
- A near-zero current means charging has stopped. It does **not** prove bypass.
- Below the cap it charges normally until about 80 %.

### Is the percentage rescaled?

**Not settled on this machine.** In the current mode it is not: `capacity` equals `charge_now / charge_full`. HP states that after certain BIOS updates, "Maximize" shows the capped level as 100 %. To test, enable it, charge until it stops, then compare `capacity`, `charge_now`, `charge_full` and `charge_full_design`. If `capacity` reads 100 % and `charge_full` dropped to about 80 % of its old 3017 mAh, it is rescaled.

## Charge inhibition: possible future route

Upstream `hp-wmi` now has `charge_behaviour` (auto, inhibit-charge, force-discharge) using HP WMI command 0x2b ([patch](https://lore.kernel.org/platform-driver-x86/20261001031012.48473-3-sim@shangen.org/)). The source on the master branch lists boards 8C17, 8C15 and 8E3B only. Neither installed Ubuntu kernel has it.

To learn whether board 880D has the firmware methods, `sudo sh collect-root-diagnostics.sh` copies the DSDT and SSDT tables into `diag/` (read-only). Method names `GBCO`/`SBCO` in them would justify a closer look; it would not prove the feature works. Enabling it would need a patched, signed module because Secure Boot is on. I have not done this and would not without your approval.

## CLI

`battery-control` (Python 3, no dependencies), tests in `test_battery_control.py` (fake sysfs, 5 pass). `profile health` and `restore` have also been run on the real machine on 7.0.0-56.

| Command | Behaviour |
|---|---|
| `status [--json]`, `capabilities [--json]` | work now, no root |
| `profile health\|automatic\|capacity` | needs root; refused on the buggy kernel |
| `restore` | puts back the value saved before the first change |
| `bypass on\|off`, `limit N` | exit 3 with an explanation |

For a Plasma 6 widget: poll `status --json`, and run profile changes through a `pkexec` helper installed in a root-owned path. Do not give a user-writable script root rights.

## Confirmed and assumed

**Confirmed:** attribute list and values; the overflow in the installed 7.0.0-44 binary and its absence from 7.0.0-56; missing threshold and `charge_behaviour` files; the profile write and restore on 7.0.0-56; the measurements above.

**Assumed or untested:** that the setting persists across a restart; the exact cap and percentage display on this BIOS; that a restart is needed; anything about GBCO/SBCO on this board. The driver source read was upstream v7.0, not Ubuntu's patched tree; the key functions were checked in the binary.

## Sources

- [HP developer blog: Battery Health Manager](https://developers.hp.com/hp-client-management/blog/improving-battery-health-battery-health-manager-upd-10122020)
- [HP support: Battery Health Manager setting change](https://support.hp.com/us-en/document/ish_5084029-5084079-16) (read only as search-result excerpts)
- [HP support: Battery Health Manager](https://support.hp.com/ca-en/document/ish_4449597-3519507-16) (read only as search-result excerpts)
- [HP Client Management Interface white paper](http://h20331.www2.hp.com/Hpsub/downloads/cmi_whitepaper.pdf)
- [hp-bioscfg source, v7.0](https://github.com/torvalds/linux/tree/v7.0/drivers/platform/x86/hp/hp-bioscfg)
