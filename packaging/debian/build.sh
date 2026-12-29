#!/bin/sh
# Builds dist/hp-battery-control_VERSION_all.deb. Needs dpkg-deb; no root.
set -eu
cd "$(dirname "$0")/../.."
version=$(sed -n 's/^__version__ = "\(.*\)"$/\1/p' batterycontrol/__init__.py)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
chmod 755 "$work"
DESTDIR="$work" PREFIX=/usr sh install.sh --stage
mkdir -p "$work/DEBIAN" dist
install -Dm644 LICENSE "$work/usr/share/doc/hp-battery-control/copyright"
size=$(du -sk "$work/usr" | cut -f1)
cat > "$work/DEBIAN/control" <<CONTROL
Package: hp-battery-control
Version: $version
Architecture: all
Maintainer: hp-battery-control contributors <noreply@users.noreply.github.com>
Installed-Size: $size
Depends: python3 (>= 3.10), pkexec, plasma-workspace (>= 4:6.0), qml6-module-org-kde-kirigami, qml6-module-org-kde-plasma-plasma5support
Recommends: libnotify-bin, qdbus-qt6
Section: utils
Priority: optional
Description: battery monitor and HP battery health profile control
 Shows battery status and history, and changes the HP Battery Health Manager
 setting on kernels verified to be safe for it.
CONTROL
dpkg-deb --root-owner-group --build "$work" "dist/hp-battery-control_${version}_all.deb"
