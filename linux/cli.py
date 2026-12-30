"""Command-line interface for Vesper."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

try:
    import session
    import vesper
except ModuleNotFoundError:
    message = 'Missing Vesper core or Python cryptography. Install both before continuing.'
    if '--json' in sys.argv:
        print(json.dumps(dict(error=message, code=4)))
    else:
        print(message, file=sys.stderr)
    sys.exit(4)


class Parser(argparse.ArgumentParser):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, allow_abbrev=False, **kwargs)

    def error(self, message):
        raise session.Error('Invalid arguments. See vspr --help.', 2)


def parse(argv):
    common = Parser(add_help=False, argument_default=argparse.SUPPRESS)
    common.add_argument('--json', action='store_true', help='print machine-readable JSON')
    common.add_argument('--no-color', action='store_true', help='use plain text')
    parser = Parser(prog='vspr', parents=[common], description='Manage a shared Vesper session.')
    parser.add_argument('--version', action='store_true')
    expiry_commands = ('connect', 'reconnect', 'relocate', 'locations', 'refresh')
    parser.add_argument('--allow-expired', '--alow-expired', action='store_true',
                        help='accept signed lists less than 24 hours past expiry')
    subs = parser.add_subparsers(dest='command')
    for op, description in {
        'connect': 'start VPN or proxy', 'disconnect': 'stop the session',
        'reconnect': 'reuse the active mode and location', 'status': 'show session and traffic',
        'locations': 'list countries and counts', 'refresh': 'fetch and verify the directory',
        'doctor': 'check local requirements',
        'relocate': 'compare servers and optionally switch to the fastest',
    }.items():
        sub = subs.add_parser(op, help=description, parents=[common])
        if op == 'connect':
            sub.add_argument('country', nargs='*', help='country code or name (default Automatic)')
            sub.add_argument('--proxy', action='store_true', help='HTTP/SOCKS5 on 127.0.0.1:10808')
        if op in expiry_commands:
            sub.add_argument('--allow-expired', '--alow-expired', action='store_true',
                             default=argparse.SUPPRESS,
                             help='accept signed lists less than 24 hours past expiry')
    args = parser.parse_args(argv)
    if args.allow_expired and args.command not in expiry_commands:
        raise session.Error('--allow-expired applies to ' + ', '.join(expiry_commands) + '.', 2)
    if bool(args.command) == args.version:
        parser.error('')
    return args


def doctor():
    def works(*cmd):
        try:
            return subprocess.run(cmd, capture_output=True, timeout=5).returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            return False

    try:
        runtime = os.access(session.runtime(), os.W_OK | os.X_OK)
    except KeyboardInterrupt:
        data, code = dict(error='Cancelled.', code=130), 130
    except (session.Error, OSError):
        runtime = False
    return dict(python=True, cryptography=True, sing_box=works(vesper.ENGINE, 'version'),
                runtime=runtime, systemd_user=bool(shutil.which('systemd-run')) and
                works('systemctl', '--user', 'show-environment'),
                pkexec=os.access('/usr/bin/pkexec', os.X_OK),
                terminal_agent=os.access('/usr/bin/pkttyagent', os.X_OK),
                setpriv=os.access('/usr/bin/setpriv', os.X_OK),
                tun=Path('/dev/net/tun').exists(),
                interface_free=not Path('/sys/class/net/vesper0').exists(),
                resolved=works('resolvectl', 'status'),
                resolver_integrated=Path('/etc/resolv.conf').resolve().parent ==
                Path('/run/systemd/resolve'))


def confirm(question):
    sys.stdout.flush()
    print(f'{question} [y/N] ', file=sys.stderr, end='', flush=True)
    return sys.stdin.readline().strip().casefold() in ('y', 'yes')


def first_run(args):
    if (args.version or args.command == 'doctor' or getattr(args, 'json', False)
            or not sys.stdin.isatty()):
        return
    state = Path(os.environ.get('XDG_STATE_HOME') or Path.home() / '.local/state')
    marker = state / 'vesper-linux' / 'cli-checked'
    if marker.exists():
        return
    failed = {name for name, ok in doctor().items() if not ok}
    if failed:
        for name in sorted(failed):
            print(name, 'check required', file=sys.stderr)
        if failed & {'python', 'cryptography', 'runtime', 'systemd_user', 'sing_box'}:
            advice = 'Fix these requirements before starting a connection.'
        elif failed - {'resolver_integrated', 'terminal_agent', 'interface_free'}:
            advice = 'Fix the VPN requirements before connecting. Proxy mode may still work.'
        else:
            advice = 'You can continue. The VPN may still work.'
        print(advice, file=sys.stderr)
        if 'resolver_integrated' in failed:
            print('Check DNS routing after connecting.', file=sys.stderr)
        if 'interface_free' in failed:
            print('vesper0 is in use. Check the active session first.', file=sys.stderr)
        if 'terminal_agent' in failed:
            print('VPN authorization may require a desktop Polkit agent.', file=sys.stderr)
        if not confirm('Continue?'):
            raise session.Error('Cancelled.', 1)
    try:
        marker.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        marker.touch(mode=0o600)
    except OSError:
        print('Could not save first-run state. Checks will repeat.', file=sys.stderr)


def relocate(args):
    current = session.request('status')
    if not current['server']:
        raise session.Error('Still selecting a server. Try again shortly.', 3)
    if not getattr(args, 'json', False):
        print('Testing server latency…', file=sys.stderr)
    ranked = session.rank_servers(args.allow_expired)
    best = ranked[0]
    same = best['server'] == current['server']
    target = next((item for item in ranked if item['server'] != current['server']), None)
    if getattr(args, 'json', False):
        return dict(current=current['server'], best=best, already_best=same, candidate=target)

    def describe(item):
        return ' · '.join(item['server'][1:]) + f" ({item['delay_ms']} ms)"

    print('Current:', ' · '.join(current['server'][1:]))
    print('Best:', describe(best))
    if same:
        print('You are already using the fastest server.')
    if not target:
        print('No other reachable server found.')
    elif confirm(('Switch to the next best server, ' + describe(target) + '?') if same
                 else 'Switch to this country and server?'):
        if 'generation' not in current:
            raise session.Error('Restart this session with the updated client first.', 3)
        return session.request('relocate', terminal=True, proxy=current['mode'] == 'proxy',
                               allow_expired=args.allow_expired, location=target['server'][0],
                               target=target['server'], expected=current['server'],
                               generation=current['generation'])
    print('Keeping the current connection.')
    return {}


def run(args):
    first_run(args)
    if args.command == 'relocate':
        return relocate(args)
    if args.version:
        return dict(version=session.VERSION)
    if args.command == 'doctor':
        return doctor()
    if args.command in ('locations', 'refresh'):
        doc, groups, codes = session.directory(args.allow_expired)
        result = dict(servers=len(groups['Automatic']), expires_at=doc['expires_at'])
        if args.command == 'locations':
            result['locations'] = [dict(country=k, code=codes[k], servers=len(v))
                                   for k, v in groups.items() if k != 'Automatic']
        return result
    return session.request(args.command, location=' '.join(getattr(args, 'country', [])) or 'Automatic',
                           proxy=getattr(args, 'proxy', False), terminal=True,
                           allow_expired=getattr(args, 'allow_expired', False))


def display(data):
    if 'version' in data:
        print('vspr', data['version'])
    elif 'locations' in data:
        for loc in data['locations']:
            print(f"{loc['code']:3} {loc['country']:30} {loc['servers']}")
    elif data.get('state') == 'connected':
        mode = 'HTTP/SOCKS5 127.0.0.1:10808' if data['mode'] == 'proxy' else 'System VPN'
        print(f"Connected · {mode} · {data['location']} · uptime {data['uptime']}s")
        if data['server']:
            print(' · '.join(data['server'][1:]))
        for label in ('download', 'upload'):
            rate = data[label + '_Bps']
            print(label, '—' if rate is None else f'{rate} B/s')
    elif 'state' in data:
        print('Disconnected')
    else:
        for key, value in data.items():
            if isinstance(value, bool):
                value = 'OK' if value else 'check required'
            print(key, value)


def main(argv):
    try:
        args = parse(argv)
        data = run(args)
        code = 4 if args.command == 'doctor' and not all(data.values()) else 0
    except KeyboardInterrupt:
        data, code = dict(error='Cancelled.', code=130), 130
    except (session.Error, OSError, subprocess.SubprocessError, ValueError) as exc:
        message, code = ((str(exc), exc.code) if isinstance(exc, session.Error)
                         else ('Service unavailable. Run vspr doctor.', 4))
        data = dict(error=message, code=code)
    if '--json' in argv:
        print(json.dumps(data))
    elif 'error' in data:
        print(data['error'], file=sys.stderr)
    else:
        display(data)
    return code


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
