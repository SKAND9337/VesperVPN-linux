#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
version=${1:?Usage: build-native.sh X.Y.Z deb|rpm}
[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]
out=$PWD/dist
mkdir -p "$out"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
root=$work/root
app=$root/usr/share/vesper-vpn
install -Dm644 -t "$app/linux" linux/{client.py,vesper.py,desktop.py,style.css}
install -Dm644 -t "$app/keys" keys/manifest_public_key.hex
install -Dm644 -t "$app/app/assets/fonts" app/assets/fonts/*
install -Dm644 -t "$app/app/assets/branding" app/assets/branding/vesper_shield.png
install -Dm644 -t "$root/usr/share/doc/vesper-vpn" LICENSE README.md
install -Dm644 -t "$root/usr/share/applications" packaging/vesper-vpn.desktop
install -Dm644 app/assets/branding/vesper_shield.png "$root/usr/share/pixmaps/vesper-vpn.png"
mkdir -p "$root/usr/bin"
cat > "$root/usr/bin/vesper-vpn" <<'SH'
#!/bin/sh
exec /usr/bin/python3 -B /usr/share/vesper-vpn/linux/client.py "$@"
SH
chmod 755 "$root/usr/bin/vesper-vpn"
case ${2:-} in
  deb)
    mkdir "$root/DEBIAN"
    cat > "$root/DEBIAN/control" <<CONTROL
Package: vesper-vpn
Version: $version
Architecture: all
Maintainer: SKAND9337 <SKAND9337@users.noreply.github.com>
Section: net
Priority: optional
Depends: python3, python3-gi, python3-cryptography, gir1.2-gtk-4.0 (>= 4.14), gir1.2-adw-1 (>= 1.4), libfontconfig1, sing-box (>= 1.14.0), pkexec, bash, util-linux, systemd-resolved
Description: GTK desktop VPN and local proxy client for the Vesper server directory
CONTROL
    dpkg-deb --root-owner-group --build "$root" "$out/vesper-vpn_${version}_all.deb"
    ;;
  rpm)
    rpmbuild -bb --define "_topdir $work/rpmbuild" --define "_rpmdir $work/rpms" \
      --define "vesper_payload $root" --define "vesper_version $version" packaging/vesper-vpn.spec
    cp "$work"/rpms/noarch/*.rpm "$out/"
    ;;
  *) echo 'Expected deb or rpm' >&2; exit 2 ;;
esac
