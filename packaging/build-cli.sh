#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
version=${1:?Expected version}
[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]
mkdir -p dist
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
name=vesper-cli-$version-linux
install -Dm644 -t "$work/$name/linux" linux/{cli,session,vesper}.py
install -Dm755 -t "$work/$name/linux" linux/vspr
ln -s linux/vspr "$work/$name/vspr"
install -Dm644 -t "$work/$name/keys" keys/manifest_public_key.hex
cp LICENSE README.md "$work/$name/"
tar -C "$work" -czf "dist/$name.tar.gz" "$name"
