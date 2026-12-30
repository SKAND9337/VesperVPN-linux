#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
version=${1:?Usage: build-native.sh X.Y.Z deb|rpm}
[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]
out=$PWD/dist
mkdir -p "$out"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
root=$work/vesper-vpn
core=$work/vesper-core/usr/share/vesper-vpn
app=$root/usr/share/vesper-vpn
install -Dm644 -t "$app/linux" linux/{client.py,desktop.py,style.css}
install -Dm644 -t "$core/keys" keys/manifest_public_key.hex
install -Dm644 -t "$core/linux" linux/{vesper,session}.py
install -Dm644 linux/cli.py "$work/vesper-cli/usr/share/vesper-vpn/linux/cli.py"
install -Dm755 linux/vspr "$work/vesper-cli/usr/bin/vspr"
for pkg in vesper-core vesper-cli; do
    install -Dm644 -t "$work/$pkg/usr/share/doc/$pkg" LICENSE
done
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
    package() {
      local pkg=$1 deps=$2 desc=$3
      mkdir "$work/$pkg/DEBIAN"
      cat > "$work/$pkg/DEBIAN/control" <<CONTROL
Package: $pkg
Version: $version
Architecture: all
Maintainer: SKAND9337 <SKAND9337@users.noreply.github.com>
Section: net
Priority: optional
Depends: $deps
Description: $desc
CONTROL
      if [[ $pkg == vesper-core ]]; then
        echo 'Recommends: pkexec, bash, util-linux, systemd-resolved' >> "$work/$pkg/DEBIAN/control"
        echo 'Replaces: vesper-vpn (<< 1.1.0)' >> "$work/$pkg/DEBIAN/control"
        echo 'Breaks: vesper-vpn (<< 1.1.0)' >> "$work/$pkg/DEBIAN/control"
      fi
      dpkg-deb --root-owner-group --build "$work/$pkg" "$out/${pkg}_${version}_all.deb"
    }
    package vesper-core 'python3, python3-cryptography, sing-box (>= 1.14.0), systemd' 'Vesper session service'
    package vesper-cli "vesper-core (= $version)" 'Vesper command line client'
    package vesper-vpn "vesper-core (= $version), python3-gi, gir1.2-gtk-4.0 (>= 4.14), gir1.2-adw-1 (>= 1.4), libfontconfig1" 'Vesper GTK desktop client'
    ;;
  rpm)
    rpmbuild -bb --define "_topdir $work/rpmbuild" --define "_rpmdir $work/rpms" \
      --define "vesper_payload $work" --define "vesper_version $version" packaging/vesper-vpn.spec
    cp "$work"/rpms/noarch/*.rpm "$out/"
    ;;
  *) echo 'Expected deb or rpm' >&2; exit 2 ;;
esac
