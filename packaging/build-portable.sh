#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
version=${1:?Usage: build-portable.sh X.Y.Z}
[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ && $(uname -m) == x86_64 ]]
out=$PWD/dist
mkdir -p "$out"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
name=vesper-vpn-$version-linux-x86_64
pyinstaller --noconfirm --clean --distpath "$work/bin" --workpath "$work/build" packaging/portable.spec
app=$work/$name
mv "$work/bin/vesper-vpn" "$app"
install -Dm644 -t "$app/keys" keys/manifest_public_key.hex
install -Dm644 -t "$app/app/assets/fonts" app/assets/fonts/*
install -Dm644 -t "$app/app/assets/branding" app/assets/branding/vesper_shield.png
cp LICENSE README.md "$app/"
tar -C "$work" -czf "$out/$name.tar.gz" "$name"
cp packaging/vesper-vpn.desktop "$app/"
cp app/assets/branding/vesper_shield.png "$app/vesper-vpn.png"
ln -s vesper-vpn "$app/AppRun"
ARCH=x86_64 APPIMAGE_EXTRACT_AND_RUN=1 appimagetool --runtime-file "${APPIMAGE_RUNTIME:?Set APPIMAGE_RUNTIME to the type-2 runtime}" "$app" "$out/$name.AppImage"
