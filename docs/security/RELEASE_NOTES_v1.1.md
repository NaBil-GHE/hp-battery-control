# v1.1: security fix (draft, not published)

Fixes unsafe firmware writes in v1. See [SECURITY.md](../../SECURITY.md).

- Profile changes are allowed only on Ubuntu `7.0.0-45-generic` or newer 7.0.0 kernels (CVE-2026-138829).
- Writing as root from user-writable code is refused.
- The diagnostics script no longer runs as root.

**Upgrade:** `sh install.sh`. Your saved original profile is kept.

## How to build it (maintainer)

```bash
git switch -c release/v1.1 v1
git apply docs/security/v1.1-security.patch   # copy the patch out of this branch first
python3 -m unittest test_battery_control
```

Then run the manual tests in [../TESTING.md](../TESTING.md) before tagging `v1.1`. The release workflow publishes any `v*` tag.
