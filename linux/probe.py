#!/usr/bin/python3
"""Compare direct, SOCKS and single-destination TUN HTTPS connectivity."""
import contextlib
from pathlib import Path
import socket
import subprocess
import threading
import time

import vesper

TARGET = '1.1.1.1'


def settings(node, port=None, stack='gvisor'):
    cfg = vesper.config([node], proxy=port is not None)
    # Pin one server, with no latency probes or DNS requests.
    cfg['outbounds'] = [node]
    cfg.pop('dns')
    cfg['route'] = dict(final=node['tag'], auto_detect_interface=port is None)
    inbound = cfg['inbounds'][0]
    if port is None:
        inbound.update(stack=stack, route_address=[TARGET + '/32'], strict_route=False,
                       dns_mode='disabled', address=['172.28.254.1/30'])
    else:
        inbound['listen_port'] = port
    return cfg


def https(port=None):
    args = ['curl', '-q', '-4', '-s', '--max-time', '8', '--output', '/dev/null',
            '--resolve', f'one.one.one.one:443:{TARGET}']
    if port is None:
        args += ['--noproxy', '*']
    else:
        args += ['--noproxy', '', '--socks5', f'127.0.0.1:{port}']
    args.extend(['--write-out', '%{http_code} tcp=%{time_connect}s tls=%{time_appconnect}s'])
    result = subprocess.run(args + ['https://one.one.one.one/'], capture_output=True, text=True)
    print(f'HTTP {result.stdout} (curl {result.returncode})')
    return result.returncode == 0 and not result.stdout.startswith('000')


@contextlib.contextmanager
def engine(node, port=None, stack='gvisor'):
    proc = vesper.launch_config(settings(node, port, stack), port is not None)
    ready = threading.Event()

    events = set()

    def monitor():
        with proc.stdout:
            for line in proc.stdout:
                if b'sing-box started' in line:
                    ready.set()
                if b'inbound/tun' in line and b'inbound connection' in line:
                    events.add('TUN connection')
                if b'outbound/' in line and b'outbound connection' in line:
                    events.add('outbound attempt')
                if b'ERROR' in line or b'FATAL' in line:
                    for reason in (b'permission denied', b'operation not permitted', b'timeout',
                                   b'connection refused', b'network is unreachable',
                                   b'connection reset', b'address already in use'):
                        if reason in line.lower():
                            print('Engine reported', reason.decode())
                            break
        ready.set()

    threading.Thread(target=monitor, daemon=True).start()
    try:
        if not ready.wait(60) or proc.poll() is not None:
            raise RuntimeError('Engine failed to start or authorization cancelled')
        yield events
    finally:
        if port is None:
            proc.stdin.close()
        else:
            proc.terminate()
        proc.wait(timeout=10)


def route():
    return subprocess.check_output(['ip', '-4', 'route', 'get', TARGET], text=True).split()


def main():
    if Path('/sys/class/net/vesper0').exists():
        raise RuntimeError('Disconnect Vesper first.')
    print('Direct HTTPS:', end=' ', flush=True)
    if not https():
        return
    doc = vesper.directory()
    if time.time() >= doc['expires_at']:
        if input('Signed list expired. Use it for this test only? [y/N] ').lower() != 'y':
            return
    groups = vesper.groups(doc)
    # Sample different countries before trying a second server in any one country.
    countries = list(groups)[1:]
    candidates = [(name, groups[name][i]) for i in range(len(groups['Automatic']))
                  for name in countries if i < len(groups[name])]
    for name, node in candidates[:8]:
        if node['server'] == TARGET:
            continue
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        print('Proxy', name, node['type'], end=': ', flush=True)
        with engine(node, port):
            if https(port):
                break
    else:
        print('No working proxy in sample. No tunnel created.')
        return
    print('Testing 1.1.1.1 only. Expect one Polkit prompt per stack.')
    for stack in ('gvisor', 'mixed'):
        print('Tunnel stack:', stack, flush=True)
        with engine(node, stack=stack) as events:
            if 'vesper0' not in route():
                raise RuntimeError('Test route did not enter vesper0')
            before = packets()
            success = https()
            after = packets()
            print('vesper0 TX / RX packets:', after[0]-before[0], '/', after[1]-before[1])
            print('Engine events:', ', '.join(sorted(events)) or 'none observed')
        if 'vesper0' in route():
            raise RuntimeError('Test route still active')
        print('Test route removed.')
        if success and stack == 'gvisor':
            print('gVisor passed. Restart the desktop client to use this stack.')
            break


def packets():
    stats = Path('/sys/class/net/vesper0/statistics')
    return [int((stats / counter).read_text()) for counter in ('tx_packets', 'rx_packets')]


if __name__ == '__main__':
    try:
        main()
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        print('Stopped:', exc)
