#!/bin/sh
# Read-only: copies firmware tables and kernel messages into ./diag for analysis.
# Changes no setting. MSDM (which holds the Windows product key) is not copied.
# Run as yourself. Only the reads use sudo; every file is created by your user,
# so no part of this user-writable script runs as root.
# shellcheck disable=SC2024  # redirects are meant to run as the user, not root
set -eu
[ "$(id -u)" -ne 0 ] || { echo "run without sudo: sh $0" >&2; exit 1; }
umask 077
out="$(cd "$(dirname "$0")" && pwd)/diag"
mkdir "$out"    # fails if it already exists, so nothing is overwritten
tables=/sys/firmware/acpi/tables
sudo /usr/bin/cat "$tables/DSDT" > "$out/DSDT.aml"
for t in "$tables"/SSDT*; do
    sudo /usr/bin/cat "$t" > "$out/${t##*/}.aml"
done
sudo /usr/bin/journalctl -k -b --no-pager \
    | grep -Ei 'bioscfg|hp.wmi|wmi|battery|ACPI (BIOS )?Error' > "$out/kernel.log" || true
echo "Done: $out"
