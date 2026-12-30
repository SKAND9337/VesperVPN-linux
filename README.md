<p align="center">
  <img src="app/assets/branding/vesper_shield.png" width="90" alt="Vesper shield">
</p>

<h1 align="center">Vesper VPN for Linux</h1>

<p align="center">A GTK 4 desktop client for Vesper’s signed server directory, powered by sing-box.</p>

This independent Linux fork of [Vesper](https://github.com/HM-dev3/Vesper)
was built and tested on CachyOS. Run a system-wide VPN using a gVisor TUN
interface or use a local HTTP/SOCKS5 proxy for individual apps.

- Pick a country or let **Automatic** choose a low-latency server.
- See the selected city, country, protocol and server address on Home.
- Track session time and live VPN transfer rates in Mbps or MB/s.
- Choose Obsidian or Studio White and optionally remember your last location.

**Privacy:** Vesper uses public exit servers. A signed directory confirms where
the list came from. It cannot guarantee the behavior of the servers. Use HTTPS.
There is **no kill switch**. If the tunnel stops, normal connectivity may resume.

## Install a release

Release packages target Fedora 44, Debian 13, and Ubuntu 24.04 LTS. Native
packages use the distribution's GTK and Python. The x86-64 AppImage and tarball
include the desktop runtime. All four formats use the host's sing-box CLI.

1. Install the **sing-box CLI** (1.14.x with gVisor and Clash API) from the
   [official DEB/RPM repository](https://sing-box.sagernet.org/en/docs/installation/package-manager/).
   Check it with `/usr/bin/sing-box version`.
2. Download your format from [Releases](https://github.com/SKAND9337/VesperVPN-linux/releases).
   Run the matching command from the download directory.

| Format | Install or launch |
| --- | --- |
| Debian / Ubuntu | `sudo apt install ./vesper-vpn_*_all.deb` |
| Fedora | `sudo dnf install ./vesper-vpn-*.noarch.rpm` |
| AppImage | `chmod +x ./vesper-vpn-*.AppImage && ./vesper-vpn-*.AppImage` |
| Tarball | `tar -xf vesper-vpn-*-linux-x86_64.tar.gz && ./vesper-vpn-*-linux-x86_64/vesper-vpn` |

After installing a native package, open **Vesper VPN** in the applications menu
or run `vesper-vpn` as your desktop user. System VPN mode needs an active
systemd-resolved service integrated with the host resolver, a desktop Polkit
agent, pkexec, util-linux and a TUN device. Check `resolvectl status` before
connecting. Local proxy mode works without changing system DNS. On machines
without FUSE, run the AppImage with `--appimage-extract-and-run`.

## Run from source on CachyOS or Arch Linux

Install the desktop dependencies and a sing-box build that includes
`with_gvisor` and `with_clash_api`. This client was developed with sing-box
1.14.11, GTK 4.14+ and libadwaita 1.4+.

```sh
sudo pacman -S --needed git gtk4 libadwaita python-gobject python-cryptography polkit util-linux curl noto-fonts-emoji
sing-box version
```

If `sing-box` is missing, install it using the
[sing-box installation guide](https://sing-box.sagernet.org/installation/).
The client expects the executable at `/usr/bin/sing-box`.

```sh
git clone https://github.com/SKAND9337/VesperVPN-linux.git
cd VesperVPN-linux
./linux/client.py
```

Launch the client as your regular desktop user. Keep the repository together
so it can find its fonts, shield and directory verification key.

## Connect

1. Wait for directory verification. Choose **Automatic** or open **Locations**
   to select a country. Automatic measures latency through candidate servers
   using Google's connectivity endpoint. The fastest download may come from
   a different location.
2. Select a mode and press the power button.
3. Press the power button again or close the window to disconnect.

| Mode | Requirements and behavior |
| --- | --- |
| System VPN | Requires a Polkit agent, `/dev/net/tun` and systemd-resolved. One authorization starts a supervisor that sets up DNS on `vesper0` and runs sing-box as your user with NET_ADMIN. |
| Local proxy | No admin access required. Configure each app for HTTP or SOCKS5 with remote DNS at `127.0.0.1:10808`. Other apps keep their normal routes. |

Home reads the selected server from sing-box’s authenticated loopback API.
The server address can differ from the public exit IP. The status reflects
engine startup and DNS setup. Verify your public IP, DNS and IPv6 behavior
before relying on the connection.

**Customize** stores preferences in `~/.config/vesper-linux/desktop.json`
or under `$XDG_CONFIG_HOME`. **Activity** keeps the last 40 events in memory.

## Server lists

The client checks Ed25519 signatures against the upstream public key and
tries up to four mirrors. If none returns a fresh directory, you can explicitly
choose a signed list less than 24 hours past expiry. Those servers may have
changed. Use **Refresh** to check again.

The client skips hostname endpoints, insecure TLS configurations and
unsupported transports. It uses the system sing-box installation and does
not pin its binary hash. WARP enrollment and standalone DNS Shield are
outside the current Linux feature set.

## Testing and troubleshooting

Run offline tests from the repository root.

```sh
python3 -B -m unittest discover -s linux -v
```

The bundled directory is a signed test fixture. The window test runs when a
GTK display is available. Tests do not change routes or connect to servers.

For live troubleshooting, start disconnected. Both tools make network requests.

- `./linux/diagnose.sh` compares HTTPS, DNS and routing before and during a
  VPN session. It uses NetworkManager's `nmcli` to check for other VPN profiles.
- `./linux/probe.py` compares a local proxy with an isolated tunnel to the
  same server. It requests authorization and temporarily routes only
  `1.1.1.1` through the test interface.

## Building releases

The **Linux packages** GitHub Actions workflow builds all four formats and
SHA256SUMS. Pull requests and manual runs produce downloadable workflow artifacts.
Pushing a tag named `vX.Y.Z` publishes a GitHub Release after package-install
and window-launch checks pass on all three distributions.

## Credits and license

Based on [HM-dev3/Vesper](https://github.com/HM-dev3/Vesper), which maintains
the server directory. This repository contains the Linux desktop client.
The [MIT license](LICENSE) retains the original copyright notice.
[Space Grotesk](app/assets/fonts/OFL-SpaceGrotesk.txt) and
[JetBrains Mono](app/assets/fonts/OFL-JetBrainsMono.txt) are distributed under
the SIL Open Font License. [sing-box](https://github.com/SagerNet/sing-box)
is installed separately.
