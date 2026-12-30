Name: vesper-vpn
Version: %{vesper_version}
Release: 1
Summary: GTK desktop VPN and local proxy client for Vesper
License: MIT AND OFL-1.1
URL: https://github.com/SKAND9337/VesperVPN-linux
BuildArch: noarch
Requires: vesper-core = %{version}-%{release}, python3-gobject, gtk4 >= 4.14, libadwaita >= 1.4
Requires: gobject-introspection, fontconfig

%description
A GTK desktop client for Vesper's signed server directory, powered by sing-box.

%package -n vesper-core
Summary: Vesper session service
License: MIT
Requires: python3, python3-cryptography, sing-box >= 1.14.0, systemd
Recommends: /usr/bin/pkexec
Recommends: /usr/bin/setpriv
Recommends: systemd-resolved

%description -n vesper-core
Shared session worker and signed directory verification.

%package -n vesper-cli
Summary: Vesper command line client
License: MIT
Requires: vesper-core = %{version}-%{release}

%description -n vesper-cli
Control Vesper sessions from the terminal.

%install
mkdir -p "%{buildroot}"
for pkg in vesper-core vesper-cli vesper-vpn; do
    cp -a "%{vesper_payload}/$pkg/." "%{buildroot}/"
done

%files -n vesper-core
%dir /usr/share/vesper-vpn
%dir /usr/share/vesper-vpn/linux
/usr/share/vesper-vpn/keys
/usr/share/vesper-vpn/linux/vesper.py
/usr/share/vesper-vpn/linux/session.py
/usr/share/doc/vesper-core

%files -n vesper-cli
/usr/bin/vspr
/usr/share/vesper-vpn/linux/cli.py
/usr/share/doc/vesper-cli

%files
/usr/bin/vesper-vpn
/usr/share/vesper-vpn/app
/usr/share/vesper-vpn/linux/client.py
/usr/share/vesper-vpn/linux/desktop.py
/usr/share/vesper-vpn/linux/style.css
/usr/share/applications/vesper-vpn.desktop
/usr/share/pixmaps/vesper-vpn.png
/usr/share/doc/vesper-vpn
