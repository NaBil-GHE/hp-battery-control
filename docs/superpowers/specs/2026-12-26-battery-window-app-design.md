# Battery control window: short design

**Intent:** change and see the battery profile without a terminal.
**Chosen by the owner:** a standalone window started from the application menu, no panel icon.

**Approaches**
- A Plasma applet package run with `plasmawindowed` (picked): uses what Plasma already ships, follows the desktop theme, can later become a panel widget unchanged.
- GTK4/libadwaita in Python: also installed, but looks foreign on Plasma.
- Kirigami with PyQt6: native, but needs a new package.

**Window (Arabic, right to left):** charge, power, health, cycles; three profiles (health, automatic, capacity); restore button.
**Privileges:** the applet runs a root-owned copy of `battery-control` in `/usr/local/libexec`; changes go through `pkexec`.
**Non-goals:** bypass, custom thresholds, background service, panel icon.
**Untested and said in the window:** the effect of the health profile on charging; a restart is assumed to be needed.
