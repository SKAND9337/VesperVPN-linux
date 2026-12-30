Name: vesper-vpn
Version: %{vesper_version}
Release: 1
Summary: GTK desktop VPN and local proxy client for Vesper
License: MIT AND OFL-1.1
URL: https://github.com/SKAND9337/VesperVPN-linux
BuildArch: noarch
Requires: python3, python3-gobject, python3-cryptography, gtk4 >= 4.14, libadwaita >= 1.4
Requires: gobject-introspection, fontconfig, sing-box >= 1.14.0, /usr/bin/pkexec, /usr/bin/setpriv, /usr/bin/bash, systemd-resolved

%description
A GTK desktop client for Vesper's signed server directory, powered by sing-box.

%install
mkdir -p "%{buildroot}"
cp -a "%{vesper_payload}/." "%{buildroot}/"

%files
/usr/bin/vesper-vpn
/usr/share/vesper-vpn
/usr/share/applications/vesper-vpn.desktop
/usr/share/pixmaps/vesper-vpn.png
/usr/share/doc/vesper-vpn
