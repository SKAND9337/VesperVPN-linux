import json
import subprocess
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch

import vesper


class LinuxClient(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = vesper.ROOT / 'app/assets/directory'
        cls.raw = (path / 'manifest.json').read_bytes()
        cls.sig = (path / 'manifest.sig').read_bytes()
        cls.now = json.loads(cls.raw)['generated_at']
        cls.doc = vesper.verify(cls.raw, cls.sig, cls.now)

    def test_signature_and_dates(self):
        with self.assertRaises(vesper.InvalidSignature):
            vesper.verify(self.raw + b' ', self.sig, self.now)
        for when in (self.now - 1, self.doc['expires_at']):
            with self.assertRaises(ValueError):
                vesper.verify(self.raw, self.sig, when)

    def test_mirror_fallback(self):
        with patch.object(vesper, 'fetch', side_effect=[
                OSError(), self.raw + b' ', self.sig, self.raw, self.sig]), \
                patch.object(vesper.time, 'time', return_value=self.now):
            self.assertEqual(vesper.directory(), self.doc)

    def test_stale_fallback(self):
        expiry = self.doc['expires_at']
        with patch.object(vesper, 'fetch', side_effect=[self.raw, self.sig] * 4), \
                patch.object(vesper.time, 'time', return_value=expiry + 420):
            self.assertEqual(vesper.directory(), self.doc)
        with self.assertRaises(ValueError):
            vesper.verify(self.raw, self.sig, expiry + vesper.STALE_LIMIT,
                          grace=vesper.STALE_LIMIT)
        with self.assertRaises(vesper.InvalidSignature):
            vesper.verify(self.raw + b' ', self.sig, expiry, grace=vesper.STALE_LIMIT)

    def test_fresh_preferred(self):
        expired = dict(self.doc, expires_at=self.now)
        with patch.object(vesper, 'fetch', return_value=b''), \
                patch.object(vesper, 'verify', side_effect=[expired, self.doc]), \
                patch.object(vesper.time, 'time', return_value=self.now):
            self.assertEqual(vesper.directory(), self.doc)

    def test_server_selection(self):
        with patch.object(vesper.socket, 'socket') as sock:
            sock.return_value.__enter__.return_value.getsockname.return_value = ('127.0.0.1', 49251)
            selector = vesper.Selector()
            self.assertNotEqual(selector.secret, vesper.Selector().secret)
        nodes = vesper.groups(self.doc)['Automatic']
        for proxy in (False, True):
            cfg = vesper.config(nodes, proxy, selector)
            api = cfg['experimental']['clash_api']
            self.assertEqual(api['external_controller'], '127.0.0.1:49251')
            self.assertEqual(api['secret'], selector.secret)
            vesper.check(json.dumps(cfg).encode())
        with patch.object(vesper.http.client, 'HTTPConnection') as connection:
            conn = connection.return_value
            response = conn.getresponse.return_value
            response.status = 200
            response.read.side_effect = [b'{"now":"first"}', b'{"now":"next"}', b'{}', b'bad']
            self.assertEqual(selector.current(), 'first')
            conn.request.assert_called_with('GET', '/proxies/best',
                                            headers={'Authorization': 'Bearer ' + selector.secret})
            self.assertEqual(selector.current(), 'next')
            self.assertIsNone(selector.current())
            self.assertIsNone(selector.current())
            response.status = 401
            self.assertIsNone(selector.current())
            conn.request.side_effect = TimeoutError()
            self.assertIsNone(selector.current())

    def test_engine(self):
        for group, nodes in vesper.groups(self.doc).items():
            for proxy in (False, True):
                with self.subTest(group=group, proxy=proxy):
                    cfg = vesper.config(nodes, proxy)
                    self.assertEqual(cfg['dns']['servers'][0]['detour'], 'best')
                    self.assertEqual(cfg['route']['final'], 'best')
                    vesper.check(json.dumps(cfg).encode())

    def test_isolated_probe(self):
        import probe
        node = vesper.groups(self.doc)['Automatic'][0]
        for port, stack in ((None, "mixed"), (None, "gvisor"), (43210, "gvisor")):
            cfg = probe.settings(node, port, stack)
            self.assertEqual(cfg['outbounds'], [node])
            self.assertNotIn('dns', cfg)
            inbound = cfg['inbounds'][0]
            if port:
                self.assertEqual(inbound['listen'], '127.0.0.1')
                self.assertEqual(inbound['listen_port'], port)
            else:
                self.assertEqual(inbound["stack"], stack)
                self.assertEqual(inbound['route_address'], ['1.1.1.1/32'])
                self.assertEqual(inbound['dns_mode'], 'disabled')
            vesper.check(json.dumps(cfg).encode())

    def test_supervisor_dns(self):
        # Model both a working resolved link and DNS setup failure. Never run
        # Polkit, modify a real interface or invoke the system resolver.
        for reject in ('none', 'dnsovertls'):
            with self.subTest(reject=reject), tempfile.TemporaryDirectory() as tmp:
                script = vesper.SUPERVISOR
                fake = """/usr/bin/bash -c '[[ -z $PATH ]] || exit 1
                    /usr/bin/mkdir vesper0
                    echo 77 > vesper0/ifindex
                    exec /usr/bin/sleep 15'"""
                script = script[:script.index('/usr/bin/setpriv')] + fake + script[script.index(' &', script.index('/usr/bin/setpriv')):]
                script = script.replace('/sys/class/net/vesper0', './vesper0')
                script = script.replace('/usr/bin/resolvectl --no-ask-password "$@" </dev/null',
                                        'echo "$*" >> calls; [[ $1 != ' + reject + ' ]]')
                result = subprocess.run(['bash', '-c', script, 'vesper', '1', '1', 'vpn'],
                                        cwd=tmp, input='{}\n', text=True,
                                        capture_output=True, timeout=5)
                calls = (Path(tmp) / 'calls').read_text().splitlines()
                self.assertEqual(calls[0], 'dns 77 172.28.254.2 fdfe:dcba:9876::2')
                self.assertEqual(calls[-1], 'revert 77')
                if reject == 'none':
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn('Vesper DNS ready', result.stdout)
                    self.assertEqual(calls[1:-1], ['dnsovertls 77 no', 'domain 77 ~.',
                                                   'default-route 77 true', 'flush-caches'])
                else:
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn('FATAL', result.stdout)
                    self.assertNotIn('Vesper DNS ready', result.stdout)

    def test_supervisor(self):
        # Substitute an unprivileged local process. Exercise the actual pipe and trap.
        for engine in ("/usr/bin/bash -c '/usr/bin/cat; exec /usr/bin/sleep 20'", '/usr/bin/cat'):
            script = vesper.SUPERVISOR
            script = script[:script.index('/usr/bin/setpriv')] + engine + script[script.index(' &', script.index('/usr/bin/setpriv')):]
            with subprocess.Popen(['bash', '-c', script], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE) as proc:
                payload = b'{"test":"$(echo untrusted)"}\n'
                proc.stdin.write(payload)
                proc.stdin.flush()
                self.assertEqual(proc.stdout.readline(), payload)
                if 'sleep' in engine:
                    proc.stdin.close()
                self.assertEqual(proc.wait(timeout=4), 0)


if __name__ == '__main__':
    unittest.main()
