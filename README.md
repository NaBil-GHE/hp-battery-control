# hp-battery-control

Battery status and firmware health profile control for HP laptops that expose `hp-bioscfg`. Investigated on an HP EliteBook 840 G8.

```bash
./battery-control status
```

```bash
./battery-control capabilities
```

```bash
sudo ./battery-control profile health
```

```bash
sudo ./battery-control restore
```

- True Bypass Charging and custom thresholds are not supported; `bypass` and `limit` say so and exit 3.
- Profile writes are refused on Ubuntu 7.0.0 kernels before `-45` with no BIOS Setup password, because of an `hp_bioscfg` heap overflow.
- On 7.0.0-56, `profile health` and `restore` work on the real machine. Whether the profile then limits charging to about 80% is not yet tested.

Details, evidence and rollback: [REPORT.md](REPORT.md).

## Window app (KDE Plasma 6)

```bash
sh install.sh
```

Then open "Battery Control" from the application menu. Changes ask for your password. Uninstall with `sh install.sh --remove`.

## Tests

```bash
python3 -m unittest test_battery_control
```
