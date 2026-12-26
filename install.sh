#!/bin/sh
# Installs the window app. Run as yourself; sudo is asked once, for the root-owned helper.
#   sh install.sh            install or update
#   sh install.sh --remove   uninstall (run restore first if you changed the profile)
set -eu
[ "$(id -u)" -ne 0 ] || { echo "run without sudo: sh $0" >&2; exit 1; }
cd "$(dirname "$0")"
helper=/usr/local/libexec/hp-battery-control
desktop="${XDG_DATA_HOME:-$HOME/.local/share}/applications/nabil.ember.battery.desktop"

if [ "${1:-}" = "--remove" ]; then
    kpackagetool6 -t Plasma/Applet -r nabil.ember.battery || true
    rm -f "$desktop"
    sudo rm -f "$helper"
    exit 0
fi

sudo install -D -o root -g root -m 755 battery-control "$helper"
if kpackagetool6 -t Plasma/Applet -s nabil.ember.battery >/dev/null 2>&1; then
    kpackagetool6 -t Plasma/Applet -u app
else
    kpackagetool6 -t Plasma/Applet -i app
fi
install -D -m 644 nabil.ember.battery.desktop "$desktop"
echo "Installed. Open 'Battery Control' from the application menu."
