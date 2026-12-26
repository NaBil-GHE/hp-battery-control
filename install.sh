#!/bin/sh
# Installs Battery Control. Run as yourself; sudo is used only for system files.
#   sh install.sh            install or update
#   sh install.sh --remove   uninstall (run restore first if you changed the profile)
#   DESTDIR=dir PREFIX=/usr sh install.sh --stage
#                            lay every file out under dir, for packages and tests
set -eu
umask 022
cd "$(dirname "$0")"

mode=install
case "${1:-}" in
    "") ;;
    --remove) mode=remove ;;
    --stage) mode=stage ;;
    *) echo "usage: sh $0 [--remove|--stage]" >&2; exit 2 ;;
esac

if [ "$mode" = stage ]; then
    [ -n "${DESTDIR:-}" ] || { echo "--stage needs DESTDIR" >&2; exit 2; }
    prefix="${PREFIX:-/usr}"
    root="$DESTDIR"
    as_root=""
    owner=""
else
    [ "$(id -u)" -ne 0 ] || { echo "run without sudo: sh $0" >&2; exit 1; }
    prefix=/usr/local
    root=""
    as_root=sudo
    owner="-o root -g root"
fi

helper="$prefix/libexec/hp-battery-control"
library="$prefix/lib/hp-battery-control"
icon="$prefix/share/icons/hicolor/scalable/apps/hp-battery-control.svg"
# polkit reads actions from here whatever the prefix.
policy=/usr/share/polkit-1/actions/io.github.nabil-ghe.hp-battery-control.policy
data="${XDG_DATA_HOME:-$HOME/.local/share}"
desktop="$data/applications/nabil.ember.battery.desktop"

# put MODE SOURCE DESTINATION
put() {
    # shellcheck disable=SC2086  # $owner is deliberately split into options
    $as_root install -D $owner -m "$1" "$2" "$root$3"
}

if [ "$mode" = remove ]; then
    # Stop the timer while the program it runs still exists.
    /usr/bin/python3 -I ./battery-control monitoring off >/dev/null \
        || echo "could not stop background monitoring" >&2
    if [ -e /var/lib/battery-control/original-profile ]; then
        echo "A saved original profile remains in /var/lib/battery-control." >&2
        echo "Reinstall and run restore, or change the setting in BIOS setup (F10)." >&2
    fi
    kpackagetool6 -t Plasma/Applet -r nabil.ember.battery || true
    rm -f "$desktop"
    sudo rm -f "$helper" "$policy" "$icon"
    sudo rm -rf "$library"
    echo "Removed. Settings and history in your home folder were kept."
    exit 0
fi

if [ "$mode" = install ]; then
    for command in python3 kpackagetool6 plasmawindowed pkexec sudo; do
        command -v "$command" >/dev/null || { echo "missing: $command" >&2; exit 1; }
    done
    /usr/bin/python3 -I -c 'import sqlite3' || { echo "missing: Python sqlite3" >&2; exit 1; }
    command -v notify-send >/dev/null || echo "note: notify-send not found, so no notifications" >&2
fi

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
sed "s|@HELPER@|$helper|" data/io.github.nabil-ghe.hp-battery-control.policy.in > "$work/policy"

# The package goes first so that the helper never runs without it.
$as_root rm -rf "$root$library"
for module in batterycontrol/*.py; do
    put 644 "$module" "$library/$module"
done
put 755 battery-control "$helper"
put 644 "$work/policy" "$policy"
put 644 data/hp-battery-control.svg "$icon"

if [ "$mode" = stage ]; then
    applet="$prefix/share/plasma/plasmoids/nabil.ember.battery"
    cp -r app "$work/app"
    sed -i "s|\"/usr/local/libexec/hp-battery-control\"|\"$helper\"|" "$work/app/contents/ui/Backend.qml"
    (cd "$work/app" && find . -type f) | while read -r file; do
        put 644 "$work/app/$file" "$applet/${file#./}"
    done
    put 644 nabil.ember.battery.desktop "$prefix/share/applications/nabil.ember.battery.desktop"
    exit 0
fi

# Version 1 had an Arabic-only window: keep that language for people upgrading.
old="$data/plasma/plasmoids/nabil.ember.battery/contents/ui"
config="${XDG_CONFIG_HOME:-$HOME/.config}/hp-battery-control/config.json"
if [ -f "$old/main.qml" ] && [ ! -f "$old/Backend.qml" ] && [ ! -e "$config" ]; then
    mkdir -p "$(dirname "$config")"
    printf '{"language": "ar"}\n' > "$config"
fi

if kpackagetool6 -t Plasma/Applet -s nabil.ember.battery >/dev/null 2>&1; then
    kpackagetool6 -t Plasma/Applet -u app
else
    kpackagetool6 -t Plasma/Applet -i app
fi
install -D -m 644 nabil.ember.battery.desktop "$desktop"
echo "Installed. Open 'Battery Control' from the application menu."
