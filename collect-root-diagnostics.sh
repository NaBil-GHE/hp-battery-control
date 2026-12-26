#!/bin/sh
# Read-only: copies firmware tables and kernel messages into ./diag for analysis.
# Changes no setting. MSDM (which holds the Windows product key) is not copied.
set -eu
[ "$(id -u)" -eq 0 ] || { echo "run with: sudo sh $0" >&2; exit 1; }
out="$(cd "$(dirname "$0")" && pwd)/diag"
mkdir "$out"    # fails if it already exists, so nothing is overwritten
cd /sys/firmware/acpi/tables
cat DSDT > "$out/DSDT.aml"
for t in SSDT*; do cat "$t" > "$out/$t.aml"; done
journalctl -k -b --no-pager | grep -Ei 'bioscfg|hp.wmi|wmi|battery|ACPI (BIOS )?Error' > "$out/kernel.log" || true
chown -R "${SUDO_USER:-root}:" "$out"
echo "Done: $out"
