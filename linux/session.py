"""Per-login Vesper service and its local client. No graphical dependencies."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from urllib.parse import quote, urlencode
import fcntl
import json
import os
from pathlib import Path
import select
import signal
import socket
import struct
import subprocess
import sys
import threading
import time

import vesper

VERSION = '1.1.0'


class Error(Exception):
    def __init__(self, message, code=4):
        super().__init__(message)
        self.code = code


def directory(allow_expired=False):
    try:
        doc = vesper.directory()
        groups = vesper.groups(doc)
        codes = {loc['country_name']: loc.get('country_code', '').upper()
                 for loc in doc['locations']}
    except Exception:
        raise Error('No usable signed directory. Check network, clock and signature.') from None
    age = time.time() - doc['expires_at']
    if age >= vesper.STALE_LIMIT:
        raise Error('Directory too old. Refresh later.')
    if age >= 0 and not allow_expired:
        raise Error('Signed directory expired. Refresh or use --allow-expired.')
    return doc, groups, codes


def rank_servers(allow_expired):
    """Measure fresh signed outbounds without taking over the active port or TUN."""
    doc, groups, _ = directory(allow_expired)
    nodes = groups['Automatic']
    labels = vesper.server_labels(doc, nodes)
    selector = vesper.Selector()
    config = dict(log=dict(disabled=True), outbounds=nodes,
                  route=dict(auto_detect_interface=True),
                  experimental=dict(clash_api=selector.options()))

    def measure(tag):
        path = '/proxies/' + quote(tag, safe='') + '/delay?' + urlencode(
            dict(url=vesper.TEST_URL, timeout=4000))
        delay = selector.query(path, timeout=5).get('delay')
        if type(delay) is int and delay > 0:
            return dict(server=list(labels[tag]), delay_ms=delay)

    proc = vesper.launch_config(config, True)
    try:
        for _ in range(50):
            if proc.poll() is not None:
                raise Error('Latency test failed to start.')
            if selector.query('/version'):
                break
            time.sleep(.1)
        else:
            raise Error('Latency test controller unavailable.')
        with ThreadPoolExecutor(max_workers=12) as pool:
            results = [item for item in pool.map(measure, labels) if item]
        if not results:
            raise Error('No server responded. Keeping the current connection.')
        return sorted(results, key=lambda item: item['delay_ms'])
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        proc.stdout.close()


def choose(location, groups, codes):
    for name in groups:
        if location.casefold() in (name.casefold(), codes.get(name, '').casefold()):
            return name
    raise Error('Unknown country. See vspr locations.', 2)


def runtime():
    root = Path(os.environ.get('XDG_RUNTIME_DIR', ''))
    if not root.is_absolute():
        raise Error('Missing XDG_RUNTIME_DIR. Use a systemd login session.')
    path = root / 'vesper'
    for item in (root, path):
        if item == path:
            item.mkdir(mode=0o700, exist_ok=True)
        info = item.lstat()
        if item.is_symlink() or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise Error('Unsafe runtime directory ownership or permissions.')
    return path


def peer(sock):
    pid, uid, _ = struct.unpack('3i', sock.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
    if uid != os.getuid():
        raise Error('Wrong socket owner.')
    return pid


def receive(sock):
    with sock.makefile('rb') as stream:
        line = stream.readline(8192)
    if not line.endswith(b'\n'):
        raise Error('Incomplete service response.')
    return json.loads(line)


def send(sock, data):
    sock.sendall(json.dumps(data).encode() + b'\n')


def spawn():
    command = [sys.executable, '-B', str(Path(__file__).resolve())]
    if getattr(sys, 'frozen', False):
        # Give an AppImage worker its own mount, independent of the GUI runtime.
        image = os.environ.get('APPIMAGE')
        command = ([image, '--appimage-extract-and-run'] if image else [sys.executable])
        command.append('--session-worker')
    result = subprocess.run(['systemd-run', '--user', '--collect', '--quiet',
                             '--property=KillMode=mixed', '--property=LimitCORE=0',
                             '--property=UMask=0077', '--', *command],
                            env=vesper.host_environment(), capture_output=True, timeout=15)
    if result.returncode:
        raise Error('Cannot start user service. Check systemctl --user status.')


@contextmanager
def authorization(pid, terminal):
    agent = None
    try:
        if terminal and sys.stdin.isatty() and Path('/usr/bin/pkttyagent').exists():
            read, write = os.pipe()
            with os.fdopen(read, 'rb') as ready, os.fdopen(write, 'wb') as notify:
                agent = subprocess.Popen(['/usr/bin/pkttyagent', '--fallback', '--process',
                                          str(pid), '--notify-fd', str(write)],
                                         pass_fds=(write,), stdout=sys.stderr)
                notify.close()
                select.select([ready], [], [], 5)
        yield
    finally:
        if agent:
            agent.terminate()
            agent.wait(timeout=5)


def request(op, *, location='Automatic', proxy=False, allow_expired=False, terminal=False,
            target=None, expected=None, generation=None):
    if terminal and op == 'reconnect':
        proxy = request('status')['mode'] == 'proxy'
    if op == 'connect' and not os.access(vesper.ENGINE, os.X_OK):
        raise Error('Missing /usr/bin/sing-box. Install sing-box before connecting.')
    path = runtime()
    with (path / 'command.lock').open('a') as lock, socket.socket(socket.AF_UNIX) as sock:
        if op != 'status':
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise Error('Another session command is in progress.', 3) from None
        sock.settimeout(5 if op == 'status' else 210)
        for attempt in range(101):
            try:
                sock.connect(str(path / 'control'))
                break
            except (FileNotFoundError, ConnectionRefusedError):
                if op != 'connect':
                    raise Error('No active session.', 3) from None
                if not attempt:
                    spawn()
                time.sleep(.1)
        else:
            raise Error('Session worker failed to start.')
        pid = peer(sock)
        with authorization(pid, terminal and not proxy and op in ('connect', 'reconnect', 'relocate')):
            args = dict(op=op, location=location, proxy=proxy, allow_expired=allow_expired)
            if op == 'relocate':
                args.update(target=target, expected=expected, generation=generation)
            send(sock, args)
            reply = receive(sock)
        if 'error' in reply:
            raise Error(reply['error'], reply['code'])
        return reply


class Engine:
    def __init__(self):
        self.proc = None
        self.selected = None
        self.rates = (None, None)

    def start(self, location, proxy, allow_expired, target=None, expected=None):
        doc, groups, codes = directory(allow_expired)
        name = choose(location, groups, codes)
        nodes = groups[name]
        labels = vesper.server_labels(doc, nodes)
        if target is not None:
            nodes = [node for node in nodes if list(labels[node['tag']]) == target]
            if not nodes:
                raise Error('Server no longer available. Run vspr relocate again.', 3)
        selector = vesper.Selector()
        if target is not None:
            vesper.check(json.dumps(vesper.config(nodes, proxy, selector)).encode())
        if expected is not None and (not self.selected or list(self.selected) != expected):
            raise Error('Active server changed. Run vspr relocate again.', 3)
        self.stop()
        self.location, self.proxy = name, proxy
        self.selected = None
        self.rates = (None, None)
        self.proc = proc = vesper.launch(nodes, proxy, selector)
        ready = threading.Event()

        def drain():
            started, dns = False, proxy
            with proc.stdout:
                for line in proc.stdout:
                    started |= b'sing-box started' in line
                    dns |= line.strip() == b'Vesper DNS ready'
                    if started and dns:
                        ready.set()

        threading.Thread(target=drain, daemon=True).start()
        deadline = time.monotonic() + 120
        while not ready.wait(.1):
            if proc.poll() is not None or time.monotonic() >= deadline:
                self.stop()
                raise Error('Startup failed. Check authorization, port availability and vspr doctor.')
        self.generation = time.monotonic_ns()
        self.started = time.monotonic()
        if target is not None:
            self.selected = labels[nodes[0]['tag']]
        threading.Thread(target=self.monitor, args=(proc, selector, labels), daemon=True).start()

    def monitor(self, proc, selector, labels):
        previous = None
        last = time.monotonic()
        while proc.poll() is None and self.proc is proc:
            tag = selector.current()
            data = selector.query('/connections')
            counters = data.get('downloadTotal'), data.get('uploadTotal')
            now = time.monotonic()
            if self.proc is not proc:
                return
            if tag in labels:
                self.selected = labels[tag]
            if all(type(n) is int for n in counters):
                if previous:
                    self.rates = tuple(max(0, round((a-b)/(now-last)))
                                       for a, b in zip(counters, previous))
                previous, last = counters, now
            time.sleep(1)

    def stop(self):
        proc = self.proc
        if proc:
            if not proc.stdin.closed:
                proc.stdin.close()
            elif proc.poll() is None:
                proc.terminate()
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            self.proc = None

    def execute(self, op, location, proxy, allow_expired, target=None, expected=None, generation=None):
        if (type(proxy) is not bool or type(allow_expired) is not bool or
                not isinstance(location, str) or not 0 < len(location) <= 128):
            raise Error('Invalid arguments.', 2)
        if op == 'connect':
            if self.proc:
                raise Error('Already connected. Disconnect first or use reconnect.', 3)
            self.start(location, proxy, allow_expired)
        elif not self.proc:
            raise Error('No active session.', 3)
        elif op == 'disconnect':
            self.stop()
            return dict(state='disconnected')
        elif op == 'reconnect':
            self.start(self.location, self.proxy, allow_expired)
        elif op == 'relocate':
            if generation != self.generation or not target or not expected or proxy != self.proxy:
                raise Error('Session changed. Run vspr relocate again.', 3)
            self.start(location, self.proxy, allow_expired, target, expected)
        elif op != 'status':
            raise Error('Invalid operation.', 2)
        down, up = self.rates
        return dict(state='connected', location=self.location, mode='proxy' if self.proxy else 'vpn',
                    generation=self.generation, server=self.selected, uptime=int(time.monotonic()-self.started),
                    download_Bps=down, upload_Bps=up)


def serve():
    path = runtime()
    address = path / 'control'
    engine = Engine()
    with (path / 'worker.lock').open('a') as lock, socket.socket(socket.AF_UNIX) as listener:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        address.unlink(missing_ok=True)
        listener.bind(str(address))
        address.chmod(0o600)
        listener.listen(8)
        listener.settimeout(.5)
        deadline = time.monotonic() + 20
        try:
            while (engine.proc and engine.proc.poll() is None) or (
                    not engine.proc and time.monotonic() < deadline):
                try:
                    conn, _ = listener.accept()
                except TimeoutError:
                    continue
                with conn:
                    conn.settimeout(8)
                    # Status polling can race the initial connect during service startup.
                    finish = engine.proc is not None
                    try:
                        peer(conn)
                        args = receive(conn)
                        finish |= args.get('op') == 'connect'
                        reply = engine.execute(**args)
                    except Error as exc:
                        reply = dict(error=str(exc), code=exc.code)
                    except Exception:
                        reply = dict(error='Session failed. Run vspr doctor.', code=4)
                    if finish and not engine.proc:
                        address.unlink(missing_ok=True)
                    try:
                        send(conn, reply)
                    except OSError:
                        pass
                    if finish and not engine.proc:
                        break
        finally:
            address.unlink(missing_ok=True)
            engine.stop()


def main():
    def shutdown(*_):
        raise SystemExit
    signal.signal(signal.SIGTERM, shutdown)
    serve()


if __name__ == '__main__':
    main()
