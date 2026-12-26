# Architecture

```
QML (app/)  ──runs──▶  battery-control  ──▶  batterycontrol/  ──▶  sysfs, SQLite, systemd --user
    │                        ▲
    └──── pkexec ────────────┘   only for profile and restore
```

The window is never privileged. It runs fixed command strings; `Backend.qml` is the only file that starts processes.

| Module | Role | Privilege |
|---|---|---|
| `monitor` | battery and mains readings | user |
| `firmware` | detect attributes, write the one allowed value | root for writes |
| `safety` | kernel allowlist, trusted code, lock | used by writes |
| `profiles` | save original, change, restore, verify after restart | root |
| `system` | device, distribution, capability states, diagnostics | user |
| `userdata` | per-user settings and paths | user only |
| `history` | SQLite, migrations, statistics, export | user only |
| `events` | notification decisions and delivery | user only |
| `service` | user systemd timer | user only |
| `cli` | commands and JSON | both |

## Privileged chain

1. `pkexec` runs the root-owned helper; the polkit action asks for an administrator password every time.
2. The helper starts `python3 -I`, refuses to continue as root if any code path is user-writable, then imports.
3. A write needs: verified kernel, known attribute and value, the lock, and a saved original.

## State

| Path | Owner | Content |
|---|---|---|
| `/var/lib/battery-control/` | root | original profile, last change, lock |
| `~/.config/hp-battery-control/` | user | settings |
| `~/.local/share/hp-battery-control/history.db` | user | samples (bounded by retention and 200,000 rows) |
| `~/.local/state/hp-battery-control/` | user | notification cooldowns |

## Performance (measured 2026-12-26 on the EliteBook 840 G8)

| Measure | v1 | 2.0.0 |
|---|---|---|
| `status --json`, median of 30 | 105 ms, 16 MiB | 120 ms, 16 MiB |
| One `monitor` sample | none | 145–156 ms, 20–25 MiB |
| Window idle CPU, 30 s, including helpers | 2.4 % | 1.4 % (10 s refresh instead of 5 s) |
| Window CPU in the first 8 s | 0.9 s | 1.9 s |
| Window memory (RSS / PSS) | 101 / 52 MiB | 114 / 65 MiB |
| `history`, 43,200 rows: 24 h / 30 days | none | 146 ms / 486 ms; database 4.9 MB |

Offscreen rendering; not a measure of battery drain. Process start and Python imports dominate the command times. History is queried only when its tab is opened.
