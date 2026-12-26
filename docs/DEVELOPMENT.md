# Development

No build step. `./battery-control` runs from the checkout for anything that needs no root.

Fake hardware: set `BATTERY_CONTROL_SYSFS` and `BATTERY_CONTROL_STATE` (ignored for root). Settings and history follow `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_STATE_HOME`.

Rules:
- Never write a second firmware attribute or widen the kernel allowlist without evidence that the kernel carries the fix.
- Only `Backend.qml` starts processes, and only with fixed words, listed keys and integers.
- New JSON fields are fine; do not rename or remove existing ones.
- A database change is a new entry in `history.MIGRATIONS`.
- A version change goes in `batterycontrol/__init__.py`, `app/metadata.json`, the PKGBUILD and the spec (a test checks).
