<p align="center">
  <img src="app/assets/branding/vesper_shield.png" width="90" alt="Vesper shield">
</p>

<h1 align="center">Vesper VPN for Linux</h1>

<p align="center">A Linux VPN and HTTP/SOCKS5 proxy client with a GTK desktop app and a standalone command-line interface.</p>

Install the desktop app, the **[vspr CLI](#terminal-client-v110)**, or both.
Start a connection in one and manage it from the other. Closing the window
or terminal keeps the session running. To stop it, use the power button or
run `vspr disconnect`.

This independent Linux fork of [Vesper](https://github.com/HM-dev3/Vesper)
verifies Vesper’s signed server directory and uses the host’s sing-box
installation. Choose a system-wide TUN connection or a local proxy for
individual apps. The CLI works without GTK or a display.

- Pick a country or let **Automatic** select a low-latency server.
- Compare reachable servers with `vspr relocate` and decide whether to switch.
- Check the selected server, session time and traffic rates in the app or
  with `vspr status --json`.

**Privacy:** Vesper uses public exit servers. A signed directory confirms where
the list came from. It cannot guarantee the behavior of the servers. Use HTTPS.
There is **no kill switch**. If the tunnel stops, normal connectivity may resume.

## Desktop installation

Release packages target Fedora 44, Debian 13, and Ubuntu 24.04 LTS. Native
desktop packages use the distribution's GTK and Python. The x86-64 AppImage and tarball
include the desktop runtime. All formats use the host's sing-box CLI.

1. Install the **sing-box CLI** (1.14.x with gVisor and Clash API) from the
   [official DEB/RPM repository](https://sing-box.sagernet.org/en/docs/installation/package-manager/).
   Check it with `/usr/bin/sing-box version`.
2. Download your format from [Releases](https://github.com/SKAND9337/VesperVPN-linux/releases).
   Run the matching command from the download directory.

| Format | Install or launch |
| --- | --- |
| Debian / Ubuntu | `sudo apt install ./vesper-core_*_all.deb ./vesper-vpn_*_all.deb` |
| Fedora | `sudo dnf install ./vesper-core-*.noarch.rpm ./vesper-vpn-*.noarch.rpm` |
| AppImage | `chmod +x ./vesper-vpn-*.AppImage && ./vesper-vpn-*.AppImage` |
| Tarball | `tar -xf vesper-vpn-*-linux-x86_64.tar.gz && ./vesper-vpn-*-linux-x86_64/vesper-vpn` |

After installing a native package, open **Vesper VPN** in the applications menu
or run `vesper-vpn` as your desktop user. System VPN mode needs an active
systemd-resolved service integrated with the host resolver, a desktop Polkit
agent, pkexec, util-linux and a TUN device. Check `resolvectl status` before
connecting. Local proxy mode works without changing system DNS. On machines
without FUSE, run the AppImage with `--appimage-extract-and-run`.

## Terminal client (v1.1.0)

Install sing-box as above, then choose one option. Download the matching
`vesper-core` alongside either native client. Both can be installed together.

```sh
# Debian 13 or Ubuntu 24.04
sudo apt install ./vesper-core_1.1.0_all.deb ./vesper-cli_1.1.0_all.deb

# Fedora 44
sudo dnf install ./vesper-core-1.1.0-1.noarch.rpm ./vesper-cli-1.1.0-1.noarch.rpm

# Arch, CachyOS or another systemd distribution with Python 3 and cryptography
tar -xf vesper-cli-1.1.0-linux.tar.gz
mkdir -p ~/.local/opt ~/.local/bin
mv vesper-cli-1.1.0-linux ~/.local/opt/
ln -s "$HOME/.local/opt/vesper-cli-1.1.0-linux/vspr" ~/.local/bin/vspr
```

Make sure `~/.local/bin` is on your PATH. On Arch, install `python-cryptography` and, for VPN mode, `polkit` and
`util-linux`. Keep the extracted tree together. From source use `./linux/vspr`.
Check release downloads with `sha256sum -c SHA256SUMS --ignore-missing`.

```sh
vspr --version
vspr doctor
vspr refresh                    # fetch and verify without saving credentials
vspr locations
vspr connect                    # automatic system VPN
vspr status
vspr relocate                   # compare servers before switching
vspr reconnect                  # same location and mode
vspr disconnect
vspr connect de                 # or vspr connect Germany
vspr disconnect
vspr connect --proxy            # HTTP and SOCKS5 on 127.0.0.1:10808
vspr disconnect
```

The first interactive command checks your setup. Only failed checks appear.
If there are warnings, press **y** to continue or **Enter** to cancel. A custom
resolver can work, but verify DNS routing yourself. Missing core dependencies
should be fixed first. After continuing, checks are recorded under
`$XDG_STATE_HOME/vesper-linux` (default `~/.local/state/vesper-linux`).
Help, version, JSON and unattended commands skip the prompt. Explicit
`vspr doctor` always shows all checks.

With a session running, `vspr relocate` fetches the signed directory and
measures latency across all countries. It offers the fastest responding
server or the runner-up if the current server is already fastest. Press
**Enter** to keep your session. Accepting restarts the current mode on
that server and may require VPN authorization again. A failed restart can
leave you disconnected. `vspr relocate --json` only reports the comparison.

Country names and codes ignore case. Only one session can run per user.
Use `--allow-expired` on each directory command, connect or reconnect to
accept a verified list less than 24 hours past expiry. Older lists always fail.
Use `--help` for options. Output is plain by default and accepts `--no-color`.

For scripts, use `vspr status --json | jq '{mode, location, uptime, download_Bps, upload_Bps}'`.
Uptime is in seconds. Rates are bytes per second and may be null until sampled.
`vspr locations --json | jq '.locations[] | select(.servers >= 2)'` filters
countries. JSON errors include `code` and `error`. Exit codes are 0 for success,
1 for declining setup, 2 for invalid input, 3 for absent or conflicting sessions and 4 for failed
checks, unavailable services or connection errors.

### Session troubleshooting

Run both clients as the same regular user. Use the shared-session desktop
and CLI from the same release. Older desktop versions start their own engine.
Disconnect and quit any older desktop instance before launching the new one. Check `systemctl --user status`
and that `$XDG_RUNTIME_DIR` belongs to your private login session. The first
connect starts a transient systemd user service. It exits on disconnect or
engine failure. The service normally ends when the user manager stops after
the last logout. No boot service or lingering is needed. Reopen the GUI or
run `vspr status` after closing the terminal or window.

VPN mode uses pkexec. On a headless host run from an interactive terminal
with pkttyagent installed. Check `resolvectl status`, resolver integration,
`/dev/net/tun` and whether `vesper0` is already in use. Doctor flags resolver
setups it cannot confirm, including custom resolv.conf files. For proxy mode
you can ignore VPN-only checks. Verify that port 10808 is free. A successful
start indicates engine readiness, not reachability of a public exit server.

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
3. Press the power button again or run `vspr disconnect` to disconnect. Closing the window leaves the session running.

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

The **Linux packages** GitHub Actions workflow builds desktop, CLI and shared core packages and
SHA256SUMS. Pull requests and manual runs produce downloadable workflow artifacts.
Pushing a tag named `vX.Y.Z` publishes a GitHub Release after package-install
and window-launch checks pass on all three distributions.

## Credits and license

Based on [HM-dev3/Vesper](https://github.com/HM-dev3/Vesper), which maintains
the server directory. This repository contains the Linux desktop and terminal clients.
The [MIT license](LICENSE) retains the original copyright notice.
[Space Grotesk](app/assets/fonts/OFL-SpaceGrotesk.txt) and
[JetBrains Mono](app/assets/fonts/OFL-JetBrainsMono.txt) are distributed under
the SIL Open Font License. [sing-box](https://github.com/SagerNet/sing-box)
is installed separately.
