# Compatibility

Monitoring and firmware writing are separate questions.

## Physically tested

| Model | BIOS | System | Monitoring | Profile write | Evidence | Limits |
|---|---|---|---|---|---|---|
| HP EliteBook 840 G8 Notebook PC | T76 01.24.02 | Ubuntu 26.04, 7.0.0-56-generic, Plasma 6.6 | yes | `health` and `restore` accepted (v1 code) | [REPORT.md](../REPORT.md) | persistence and charging effect unverified; 2.0.0 installed and read-only use works, its write path not run on hardware |

## Community reported

None.

## Mock tested only

| Configuration | What the tests show |
|---|---|
| Debian, Arch, Fedora, openSUSE release strings | monitoring runs, writes are refused |
| Batteries reporting energy instead of charge; several batteries; peripherals | parsed or skipped correctly |
| Alternative HP value strings ("Maximize my battery health" …) | detected; never seen on hardware |
| No `hp-bioscfg` | profiles hidden, monitoring works |

## Unknown

Every other model, BIOS and distribution. Window, tray and packages have not been run on any distribution but the tested one.

To report a machine, attach the output of `battery-control diagnostics --json`.
