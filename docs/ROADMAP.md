# Roadmap

Baseline (2026-12-26, branch `refactor/core-reliability`, Phase 1 uncommitted): 33 tests pass.

`[x]` done and tested with fake data; `[~]` done with gaps listed.

- [x] 1.1 Validation and security hardening. Gap: ShellCheck and QML checks only in CI, not yet run.
- [x] 1.2 Security release preparation (v1.1 patch, SECURITY, changelog, notes). Not published.
- [~] 2 UI redesign. Gaps: keyboard and screen-reader use untested; no appearance settings beyond language.
- [~] 3 Monitoring and history. Gaps: no custom time range; history is keyed by battery name, so a replaced battery continues the same series.
- [~] 4 Plasma integration. Gaps: tray and panel not tried in a real shell; no "profile requested" notification (the window shows it); quitting the tray entry means removing it; the window has no autostart.
- [~] 5 Compatibility. Gaps: only one physical machine; other distributions simulated.
- [x] 6 Architecture and performance (measurements in ARCHITECTURE.md).
- [~] 7 Packaging. `.deb` built, not installed; PKGBUILD and RPM never built.
- [x] 8 Documentation and identity. No license file (owner's decision).
- [x] 9 Final QA: see RELEASE_CHECKLIST.md.

## Decisions

- The GUI stays a Plasma applet (window via `plasmawindowed`, and the same package for panel and tray). It needs no new dependency and keeps what already works.
- Monitoring is a user-level systemd timer running a one-shot command. It is off until the user turns it on. No resident service.
- Firmware writes stay limited to one attribute on verified kernels.
