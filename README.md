<p align="center">
  <img src="app/assets/branding/vesper_shield.png" width="90" alt="Vesper shield">
</p>

<h1 align="center">Vesper VPN for Linux</h1>

<p align="center">A Linux VPN and HTTP/SOCKS5 proxy client with a GTK desktop app and a standalone command-line interface.</p>

Install the desktop app, the CLI, or both.
Start and manage the connection from one, or both. Closing the window
or terminal keeps the session running. To stop it, use the disconnect button or
CLI command.

This independent Linux fork of [Vesper](https://github.com/HM-dev3/Vesper)
verifies Vesper’s signed server directory and uses the host’s `sing-box`
installation. Choose a system-wide TUN connection or a local proxy for
individual apps. The CLI works without GTK or a display.

- Pick a country or let **Automatic** select a low-latency server.
- Compare reachable servers with `vspr relocate` and decide whether to switch.
- Check the selected server, session time and traffic rates in the app or
  with `vspr status --json`.

**Privacy:** Vesper uses public exit servers. A signed directory confirms where
the list came from. It cannot guarantee the behavior of the servers. Use HTTPS.
There is **no kill switch**. If the tunnel stops, normal connectivity may resume.

## Installation Process

Choose **GUI** for the desktop app, **CLI** for the `vspr` terminal command, or install both to manage the same connection. The CLI works without a display or GTK. These instructions cover [Vesper 1.1.0](https://github.com/SKAND9337/VesperVPN-linux/releases/tag/v1.1.0).

| Installation method | Architecture | Downloads |
| --- | --- | --- |
| [Universal Linux installation](#universal-linux-installation) | x86_64 desktop, architecture-independent CLI | AppImage, desktop tarball or CLI tarball |
| [Ubuntu 24.04 LTS](#ubuntu-2404-lts) or [Debian 13](#debian-13) | amd64 | Native DEBs |
| [Fedora 44](#fedora-44) | x86_64 | Native RPMs |
| [Arch Linux and CachyOS](#arch-linux-and-cachyos) | x86_64 | Prerequisites for the universal downloads |

Run `uname -m` to check your CPU. `x86_64` and `amd64` both mean 64-bit Intel or AMD. The DEBs (`all`), RPMs (`noarch`) and Python CLI archive contain architecture-independent Vesper code. They still need compatible host dependencies. The portable desktop builds are x86_64 only. ARM installations have not been tested.

1. Download the files for your distribution below into the same folder. Open a terminal there. If upgrading, disconnect and close the old app first.
2. Download [SHA256SUMS](https://github.com/SKAND9337/VesperVPN-linux/releases/download/v1.1.0/SHA256SUMS) and run `sha256sum -c SHA256SUMS --ignore-missing`. Check that every Vesper file you downloaded says `OK`.
3. Install **sing-box** and your chosen client using the steps below. If you already have sing-box 1.14.x, skip the sing-box installation step. Use a regular user account with a systemd user session. Only the package installation commands need `sudo`.

### Universal Linux Installation

**The AppImage and portable tarballs work across compatible Linux distributions**, including Ubuntu, Debian, Fedora, Arch Linux and CachyOS. Each includes the Vesper core. The desktop builds also include the GTK runtime.

All three downloads use the host’s `/usr/bin/sing-box` and a systemd user session. If sing-box is missing, follow the prerequisite step for your distribution below, then return here. Choose one desktop format and add the CLI if you want terminal control.

#### AppImage (GUI, x86_64)

Download the [x86_64 AppImage](https://github.com/SKAND9337/VesperVPN-linux/releases/download/v1.1.0/vesper-vpn-1.1.0-linux-x86_64.AppImage), then run

```sh
chmod +x vesper-vpn-1.1.0-linux-x86_64.AppImage
./vesper-vpn-1.1.0-linux-x86_64.AppImage
```

If FUSE is unavailable, add `--appimage-extract-and-run` to the launch command.

#### Portable desktop tarball (GUI, x86_64)

Download the [desktop tarball](https://github.com/SKAND9337/VesperVPN-linux/releases/download/v1.1.0/vesper-vpn-1.1.0-linux-x86_64.tar.gz) and run

```sh
tar -xf vesper-vpn-1.1.0-linux-x86_64.tar.gz
./vesper-vpn-1.1.0-linux-x86_64/vesper-vpn
```

#### Portable CLI tarball

This requires Python 3 and the `cryptography` module. Download the [CLI tarball](https://github.com/SKAND9337/VesperVPN-linux/releases/download/v1.1.0/vesper-cli-1.1.0-linux.tar.gz). Keep its files together and link the launcher into your personal bin directory.

```sh
mkdir -p "$HOME/.local/opt" "$HOME/.local/bin"
tar -xf vesper-cli-1.1.0-linux.tar.gz -C "$HOME/.local/opt"
ln -s "$HOME/.local/opt/vesper-cli-1.1.0-linux/vspr" "$HOME/.local/bin/vspr"
export PATH="$HOME/.local/bin:$PATH"
vspr doctor
```

If your shell doesn't already include `~/.local/bin` on its PATH, add the export line to your shell startup file. If the link already exists, check `command -v vspr` before replacing it.

### Native Package Installation

**Download `vesper-core` alongside your preferred DEB or RPM client.** If you install both clients, they share one copy of the core.

#### Ubuntu 24.04 LTS

Install [sing-box for amd64](https://github.com/SagerNet/sing-box/releases/download/v1.14.12/sing-box_1.14.12_linux_amd64.deb) if you don't already have a compatible 1.14.x build. Download the [core DEB](https://github.com/SKAND9337/VesperVPN-linux/releases/download/v1.1.0/vesper-core_1.1.0_all.deb) once for either client.

```sh
sudo apt install --no-install-recommends ./sing-box_1.14.12_linux_amd64.deb
```

**GUI** · Download the [desktop DEB](https://github.com/SKAND9337/VesperVPN-linux/releases/download/v1.1.0/vesper-vpn_1.1.0_all.deb), then run

```sh
sudo apt install --no-install-recommends ./vesper-core_1.1.0_all.deb ./vesper-vpn_1.1.0_all.deb
vesper-vpn
```

**CLI** · Download the [CLI DEB](https://github.com/SKAND9337/VesperVPN-linux/releases/download/v1.1.0/vesper-cli_1.1.0_all.deb), then run

```sh
sudo apt install --no-install-recommends ./vesper-core_1.1.0_all.deb ./vesper-cli_1.1.0_all.deb
vspr doctor
```

#### Debian 13

Install [sing-box for amd64](https://github.com/SagerNet/sing-box/releases/download/v1.14.12/sing-box_1.14.12_linux_amd64.deb) if needed. Download the [core DEB](https://github.com/SKAND9337/VesperVPN-linux/releases/download/v1.1.0/vesper-core_1.1.0_all.deb) for either client.

```sh
sudo apt install --no-install-recommends ./sing-box_1.14.12_linux_amd64.deb
```

**GUI** · Download the [desktop DEB](https://github.com/SKAND9337/VesperVPN-linux/releases/download/v1.1.0/vesper-vpn_1.1.0_all.deb), then run

```sh
sudo apt install --no-install-recommends ./vesper-core_1.1.0_all.deb ./vesper-vpn_1.1.0_all.deb
vesper-vpn
```

**CLI** · Download the [CLI DEB](https://github.com/SKAND9337/VesperVPN-linux/releases/download/v1.1.0/vesper-cli_1.1.0_all.deb), then run

```sh
sudo apt install --no-install-recommends ./vesper-core_1.1.0_all.deb ./vesper-cli_1.1.0_all.deb
vspr doctor
```

#### Fedora 44

Install [sing-box for x86_64](https://github.com/SagerNet/sing-box/releases/download/v1.14.12/sing-box_1.14.12_linux_x86_64.rpm) if needed. Download the [core RPM](https://github.com/SKAND9337/VesperVPN-linux/releases/download/v1.1.0/vesper-core-1.1.0-1.noarch.rpm) for either client.

```sh
sudo dnf install --setopt=install_weak_deps=False ./sing-box_1.14.12_linux_x86_64.rpm
```

**GUI** · Download the [desktop RPM](https://github.com/SKAND9337/VesperVPN-linux/releases/download/v1.1.0/vesper-vpn-1.1.0-1.noarch.rpm), then run

```sh
sudo dnf install --setopt=install_weak_deps=False ./vesper-core-1.1.0-1.noarch.rpm ./vesper-vpn-1.1.0-1.noarch.rpm
vesper-vpn
```

**CLI** · Download the [CLI RPM](https://github.com/SKAND9337/VesperVPN-linux/releases/download/v1.1.0/vesper-cli-1.1.0-1.noarch.rpm), then run

```sh
sudo dnf install --setopt=install_weak_deps=False ./vesper-core-1.1.0-1.noarch.rpm ./vesper-cli-1.1.0-1.noarch.rpm
vspr doctor
```

### Arch Linux and CachyOS

If sing-box is missing, install it with pacman.

```sh
sudo pacman -S --needed sing-box
```

For the CLI, install Python and cryptography if missing.

```sh
sudo pacman -S --needed python python-cryptography
```

Then follow [Universal Linux Installation](#universal-linux-installation) for the AppImage, desktop tarball or CLI tarball.

### Start your first connection

- **GUI** · Open **Vesper VPN**, choose **System VPN**, select **Automatic** or a country, then press the power button and authorize the connection.
- **CLI** · Run `vspr connect`, authorize the connection and check `vspr status`. For a specific country, use a command such as `vspr connect de`.
- **Proxy only** · Choose **Local proxy** or run `vspr connect --proxy`. Configure individual applications to use HTTP or SOCKS5 at `127.0.0.1:10808`. This mode does not change system DNS.

Closing the window or terminal leaves the session running. Press the power button again or use `vspr disconnect` to stop it.

## CLI commands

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

System VPN mode needs a Polkit agent and an active systemd-resolved service integrated with the host resolver. If connecting fails, check `resolvectl status` and run `vspr doctor` if you have the CLI.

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
sudo pacman -S --needed git gtk4 libadwaita python-gobject python-cryptography curl noto-fonts-emoji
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

## Connection modes

Automatic measures latency through candidate servers using Google's connectivity
endpoint. The fastest download may come from a different location.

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
