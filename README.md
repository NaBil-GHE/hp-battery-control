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
- The privileged write path is not yet tested on real hardware.

Details, evidence and rollback: [REPORT.md](REPORT.md).

## Tests

```bash
python3 -m unittest test_battery_control
```
