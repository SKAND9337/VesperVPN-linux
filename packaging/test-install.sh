#!/usr/bin/env bash
set -euo pipefail
cd /repo/dist
sha256sum -c SHA256SUMS
engine=https://github.com/SagerNet/sing-box/releases/download/v1.14.11/sing-box_1.14.11_linux
check_cli() {
    unset DISPLAY WAYLAND_DISPLAY
    vspr --version
    vspr --help
    vspr --json --version | python3 -c 'import json,sys; assert json.load(sys.stdin)["version"]'
    tar -xf ./vesper-cli-*.tar.gz -C /tmp
    /tmp/vesper-cli-*-linux/vspr --version
    local runtime
    runtime=$(mktemp -d)
    if XDG_RUNTIME_DIR="$runtime" vspr status --json > "$runtime/result"; then
        exit 1
    else
        [[ $? == 3 ]]
    fi
    python3 -c 'import json,sys; assert json.load(sys.stdin)["code"] == 3' < "$runtime/result"
}
if command -v apt-get >/dev/null; then
    export DEBIAN_FRONTEND=noninteractive
    apt-get update
    apt-get install -y ca-certificates curl
    curl -fLsS --retry 3 "${engine}_amd64.deb" -o /tmp/sing-box.deb
    apt-get install -y --no-install-recommends /tmp/sing-box.deb ./vesper-core*.deb ./vesper-cli*.deb
    check_cli
    apt-get install -y ./vesper-vpn*.deb xvfb xauth xdotool dbus-x11 adwaita-icon-theme
else
    curl -fLsS --retry 3 "${engine}_x86_64.rpm" -o /tmp/sing-box.rpm
    dnf install -y --setopt=install_weak_deps=False /tmp/sing-box.rpm ./vesper-core*.rpm ./vesper-cli*.rpm tar gzip
    check_cli
    dnf install -y ./vesper-vpn*.rpm xorg-x11-server-Xvfb xdotool dbus-daemon adwaita-icon-theme tar gzip
fi
export DISPLAY=:99 GTK_A11Y=none GDK_BACKEND=x11 GSK_RENDERER=cairo
Xvfb "$DISPLAY" -screen 0 1280x1024x24 -nolisten tcp &
trap 'kill $! 2>/dev/null || true' EXIT
for ((i=0; i<50; i++)); do
    [[ -S /tmp/.X11-unix/X99 ]] && break
    sleep .1
done
dbus-run-session -- /usr/bin/python3 -B -m unittest discover -s /repo/linux -v
dbus-run-session -- /repo/packaging/smoke.sh /usr/bin/vesper-vpn
tar -xf ./vesper-vpn-*.tar.gz -C /tmp
dbus-run-session -- /repo/packaging/smoke.sh /tmp/vesper-vpn-*-linux-x86_64/vesper-vpn
install -m755 ./*.AppImage /tmp/Vesper.AppImage
dbus-run-session -- /repo/packaging/smoke.sh /tmp/Vesper.AppImage --appimage-extract-and-run
