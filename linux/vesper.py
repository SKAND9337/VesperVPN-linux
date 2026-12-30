"""Personal Linux client for Vesper's signed node directory."""
import base64
import http.client
import ipaddress
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import time
import urllib.request

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature

ROOT = Path(__file__).resolve().parents[1]
KEY = Ed25519PublicKey.from_public_bytes(bytes.fromhex(
    (ROOT / 'keys/manifest_public_key.hex').read_text()))
MIRRORS = (
    'https://hasibm.com/vesper/',
    'https://hm-dev3.github.io/Vesper/',
    'https://raw.githubusercontent.com/HM-dev3/Vesper/gh-pages/',
    'https://cdn.jsdelivr.net/gh/HM-dev3/Vesper@gh-pages/',
)
ENGINE = '/usr/bin/sing-box'
TEST_URL = 'https://www.gstatic.com/generate_204'


STALE_LIMIT = 24 * 3600


def verify(data, signature, now, *, grace=0):
    KEY.verify(base64.b64decode(signature.strip(), validate=True), data)
    doc = json.loads(data)
    if doc['schema_version'] != 1:
        raise ValueError('Unsupported directory version')
    if doc['generated_at'] > now:
        raise ValueError('Directory dated in the future. Check your system clock.')
    if doc['expires_at'] <= doc['generated_at'] or now >= doc['expires_at'] + grace:
        raise ValueError('Directory expired. Try refreshing later.')
    return doc


def fetch(url):
    with urllib.request.urlopen(url, timeout=6) as response:
        return response.read(4_000_000)


def directory():
    error = 'Directory unavailable'
    stale = None
    for mirror in MIRRORS:
        try:
            data = fetch(mirror + 'manifest.json')
            sig = fetch(mirror + 'manifest.sig')
            now = time.time()
            doc = verify(data, sig, now, grace=STALE_LIMIT)
            if doc['expires_at'] > now:
                return doc
            if stale is None or doc['generated_at'] > stale['generated_at']:
                stale = doc
        except (OSError, ValueError, KeyError, InvalidSignature) as exc:
            error = str(exc) or 'Invalid signature'
    if stale is not None:
        return stale
    raise ValueError(error)


def outbound(node):
    c = node['config']
    kind = node['protocol']
    # Use numeric endpoints to avoid needing a second, direct DNS resolver.
    try:
        address = ipaddress.ip_address(node['host'])
    except ValueError:
        return None
    if not address.is_global or c.get('insecure'):
        return None
    out = dict(tag=node['id'], server=str(address), server_port=node['port'], type=kind)
    if kind == 'shadowsocks':
        return dict(out, method=c['method'], password=c['password'])
    if kind not in ('trojan', 'vless_reality', 'tuic', 'hysteria2') or not c.get('tls'):
        return None
    tls = dict(enabled=True, server_name=c.get('sni') or str(address))
    out['tls'] = tls
    if kind == 'vless_reality':
        out.update(type='vless', uuid=c['uuid'])
        if c.get('flow'):
            out['flow'] = c['flow']
        tls['utls'] = dict(enabled=True, fingerprint=c.get('fingerprint') or 'chrome')
        if c.get('reality_public_key'):
            tls['reality'] = dict(enabled=True, public_key=c['reality_public_key'],
                                  short_id=c.get('reality_short_id', ''))
    else:
        out['password'] = c['password']
        if kind == 'tuic':
            out['uuid'] = c['uuid']
            tls['alpn'] = ['h3']
        if kind == 'hysteria2' and c.get('obfs'):
            out['obfs'] = dict(type=c['obfs'], password=c['obfs_password'])
    net = c.get('network')
    if net == 'grpc':
        out['transport'] = dict(type='grpc', service_name=c.get('service_name', ''))
    elif net == 'ws':
        out['transport'] = dict(type='ws', path=c.get('path') or '/')
        if c.get('host_header'):
            out['transport']['headers'] = {'Host': c['host_header']}
    elif net not in ('tcp', '', None):
        return None
    return out


def groups(doc):
    countries = {}
    for loc in doc['locations']:
        for node in loc['nodes']:
            out = outbound(node)
            if out:
                countries.setdefault(loc['country_name'], {})[out['tag']] = out
    if not countries:
        raise ValueError('No compatible servers')
    all_nodes = {k: v for group in countries.values() for k, v in group.items()}
    return {'Automatic': list(all_nodes.values()),
            **{k: list(v.values()) for k, v in sorted(countries.items())}}


class Selector:
    """Read sing-box's current URLTest selection over a session-only loopback API."""

    def __init__(self):
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            self.port = sock.getsockname()[1]
        self.secret = secrets.token_urlsafe(32)

    def options(self):
        return dict(external_controller=f'127.0.0.1:{self.port}', secret=self.secret)

    def current(self):
        tag = self.query('/proxies/best').get('now')
        return tag if isinstance(tag, str) else None

    def query(self, path, timeout=1.5):
        # Direct loopback connection, never follow redirects or use system proxies.
        conn = http.client.HTTPConnection('127.0.0.1', self.port, timeout=timeout)
        try:
            conn.request('GET', path, headers={'Authorization': f'Bearer {self.secret}'})
            response = conn.getresponse()
            if response.status == 200:
                result = json.loads(response.read(65536))
                if isinstance(result, dict):
                    return result
        except (OSError, http.client.HTTPException, ValueError):
            pass
        finally:
            conn.close()
        return {}


def config(nodes, proxy=False, selector=None):
    pool = dict(type='urltest', tag='best', outbounds=[n['tag'] for n in nodes],
                url=TEST_URL, interval='3m', tolerance=30)
    inbound = (dict(type='mixed', listen='127.0.0.1', listen_port=10808) if proxy else
               dict(type='tun', interface_name='vesper0', mtu=1400,
                    address=['172.28.254.1/30', 'fdfe:dcba:9876::1/126'],
                    auto_route=True, strict_route=True, stack='gvisor'))
    resolver = dict(type='https', server='1.1.1.1', detour='best', tag='tunnel-dns')
    route = dict(final='best', auto_detect_interface=not proxy,
                 default_domain_resolver='tunnel-dns',
                 rules=[dict(port=53, action='hijack-dns')])
    cfg = dict(log=dict(level='info', timestamp=False), inbounds=[inbound],
               dns=dict(servers=[resolver]), route=route, outbounds=[pool, *nodes])
    if selector:
        cfg['experimental'] = dict(clash_api=selector.options())
    return cfg


# A fixed shell program watches the worker pipe. No directory data is shell code.
# Run the engine as the desktop user with only NET_ADMIN. Drop it on pipe EOF.
SUPERVISOR = r'''
set -eu
IFS= read -r config
mode=${3:-probe}
link=
if [[ $mode == vpn && -e /sys/class/net/vesper0 ]]; then
    echo 'FATAL vesper0 is already in use'
    exit 1
fi
# Keep TUN DNS interception enabled. Only this supervisor invokes resolvectl.
# sing-tun discovers it via PATH, so give the engine no external command path.
printf '%s\n' "$config" | PATH='' /usr/bin/setpriv --reuid="$1" --regid="$2" --clear-groups \
    --inh-caps=+net_admin --ambient-caps=+net_admin --bounding-set=-all,+net_admin \
    --no-new-privs --pdeathsig TERM /usr/bin/sing-box run -c stdin &
pid=$!
resolve() {
    /usr/bin/resolvectl --no-ask-password "$@" </dev/null
}
cleanup() {
    if [[ -n $link && -e /sys/class/net/vesper0/ifindex ]]; then
        resolve revert "$link" || true
    fi
    kill -TERM "$pid" 2>/dev/null || true
    wait "$pid" || true
}
trap cleanup EXIT
if [[ $mode == vpn ]]; then
    # resolved may learn of the new link slightly after the kernel creates it.
    for ((i=0; i<100; i++)); do
        kill -0 "$pid" 2>/dev/null || exit 1
        if [[ -r /sys/class/net/vesper0/ifindex ]]; then
            link=$(</sys/class/net/vesper0/ifindex)
            if resolve dns "$link" 172.28.254.2 fdfe:dcba:9876::2 2>/dev/null; then
                break
            fi
        fi
        /usr/bin/sleep 0.1
    done
    if (( i == 100 )) || ! resolve dnsovertls "$link" no ||
       ! resolve domain "$link" '~.' || ! resolve default-route "$link" true ||
       ! resolve flush-caches; then
        echo 'FATAL Could not configure DNS for vesper0. Check systemd-resolved.'
        exit 1
    fi
    echo 'Vesper DNS ready'
fi
while kill -0 "$pid" 2>/dev/null; do
    read -r -t 1 && break || status=$?
    if ((status <= 128)); then break; fi
done
'''


def host_environment():
    # PyInstaller prepends its bundled libraries to the search path. Host
    # sing-box and pkexec must load their distribution's system libraries.
    if not getattr(sys, 'frozen', False):
        return None
    env = os.environ.copy()
    original = env.pop('LD_LIBRARY_PATH_ORIG', None)
    if original is None:
        env.pop('LD_LIBRARY_PATH', None)
    else:
        env['LD_LIBRARY_PATH'] = original
    return env


def check(payload):
    result = subprocess.run([ENGINE, 'check', '-c', 'stdin'], input=payload,
                            capture_output=True, timeout=15, env=host_environment())
    if result.returncode:
        raise ValueError('sing-box rejected the configuration')


def launch(nodes, proxy, selector=None):
    return launch_config(config(nodes, proxy, selector), proxy)


def launch_config(cfg, proxy):
    payload = json.dumps(cfg).encode()
    check(payload)
    if proxy:
        cmd = [ENGINE, 'run', '-c', 'stdin']
    else:
        if not Path('/dev/net/tun').exists():
            raise ValueError('Missing /dev/net/tun. Check the tun kernel module.')
        cmd = ['/usr/bin/pkexec', '/usr/bin/bash', '-c', SUPERVISOR, 'vesper',
               str(os.getuid()), str(os.getgid()),
               'probe' if cfg['inbounds'][0].get('dns_mode') == 'disabled' else 'vpn']
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, cwd='/', env=host_environment())
    try:
        proc.stdin.write(payload + b'\n')
        proc.stdin.flush()
        if proxy:
            proc.stdin.close()
    except BrokenPipeError:
        proc.wait()
        raise ValueError('Launch failed or authorization cancelled')
    return proc


def server_labels(doc, nodes):
    """Map engine tags to display data without copying credentials into the UI."""
    locations = {node['id']: (loc['country_name'], loc.get('city') or '')
                 for loc in doc['locations'] for node in loc['nodes']}
    labels = {}
    for node in nodes:
        country, city = locations[node['tag']]
        place = f'{country} · {city}' if city and city != country else country
        protocol = {'shadowsocks': 'Shadowsocks', 'trojan': 'Trojan',
                    'hysteria2': 'Hysteria 2'}.get(node['type'], node['type'].upper())
        host = node['server']
        if ':' in host:
            host = f'[{host}]'
        labels[node['tag']] = (country, place, f"{protocol}  ·  {host}:{node['server_port']}")
    return labels
