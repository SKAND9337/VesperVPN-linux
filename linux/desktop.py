"""Presentation and session values for the Vesper desktop client."""
import ctypes
import json
import os
from pathlib import Path

PREFS = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config') / 'vesper-linux' / 'desktop.json'
DEFAULTS = dict(light=False, megabits=True, remember=True, location='Automatic')


def preferences(path=PREFS):
    try:
        saved = json.loads(path.read_text())
    except (OSError, ValueError):
        saved = {}
    if not isinstance(saved, dict):
        saved = {}
    return {key: saved[key] if type(saved.get(key)) is type(default) else default
            for key, default in DEFAULTS.items()}


def save(prefs, path=PREFS):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(prefs))
    temp.replace(path)


def load_fonts(directory):
    # Register the upstream variable fonts only in this process.
    fc = ctypes.CDLL('libfontconfig.so.1')
    fc.FcConfigGetCurrent.restype = ctypes.c_void_p
    fc.FcConfigAppFontAddFile.argtypes = (ctypes.c_void_p, ctypes.c_char_p)
    for font in ('SpaceGrotesk.ttf', 'JetBrainsMono.ttf'):
        fc.FcConfigAppFontAddFile(fc.FcConfigGetCurrent(), os.fsencode(directory / font))


def flag(code):
    if len(code) == 2 and code.isascii() and code.isalpha():
        return ''.join(chr(0x1f1e6 + ord(c) - 65) for c in code.upper())
    return ''


def traffic(path=Path('/sys/class/net/vesper0/statistics')):
    try:
        return tuple(int((path / name).read_text()) for name in ('rx_bytes', 'tx_bytes'))
    except (OSError, ValueError):
        return None


def rates(before, after, elapsed, megabits):
    if not before or not after or elapsed <= 0 or any(a < b for b, a in zip(before, after)):
        return ('—', '—')
    scale, unit = (8, 'Mbps') if megabits else (1, 'MB/s')
    return tuple(f'{(a-b)*scale/elapsed/1e6:.2f} {unit}' for b, a in zip(before, after))


def duration(seconds):
    minutes, seconds = divmod(int(seconds), 60)
    return f'{minutes//60:02}:{minutes%60:02}:{seconds:02}'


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
