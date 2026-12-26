# Release checklist

1. All tests pass locally, including `test_gui` on a KDE machine.
2. CI and CodeQL are green.
3. Versions agree; `CHANGELOG.md` has the date.
4. Manual checklist in [TESTING.md](TESTING.md) done and recorded.
5. `SECURITY.md` supported-versions table updated.
6. Tag `vN` only with the owner's approval. The workflow creates a **draft** release with the source archive, `.deb` and `SHA256SUMS`; publish it by hand. Never move a published tag.

## Assessment (2026-12-26)

The owner published `v2` (source only, with a warning on the release page) although the source install was still assessed **NO-GO**. The blockers below remain open.

| Artifact | Verdict | Blockers |
|---|---|---|
| v1.1 security patch | **GO after one hardware check** | apply and restore once on the EliteBook; its window text change is untested |
| 2.0.0 source install | **NO-GO** | installed and opened on the EliteBook; no profile change, password dialog or timer tried there |
| 2.0.0 `.deb` | **NO-GO** | never installed; no license |
| Arch `PKGBUILD`, RPM spec | **NO-GO** | never built |

No license file: publishing packages for others to redistribute needs the owner to choose one.
