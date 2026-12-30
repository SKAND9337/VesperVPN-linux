"""Offline protocol tests with a real Unix socket and a disposable engine process."""
import contextlib
import io
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

import cli
import session
import vesper


class Sessions(unittest.TestCase):
    def setUp(self):
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        tmp = stack.enter_context(tempfile.TemporaryDirectory())
        stack.enter_context(patch.dict(os.environ, XDG_RUNTIME_DIR=tmp))
        fixture = vesper.ROOT / 'app/assets/directory'
        self.doc = json.loads((fixture / 'manifest.json').read_bytes())
        self.doc['expires_at'] = time.time() + 60
        stack.enter_context(patch.object(vesper, 'directory', return_value=self.doc))
        stack.enter_context(patch.object(vesper, 'launch', side_effect=self.launch))
        stack.enter_context(patch.object(vesper.Selector, 'current', return_value=None))
        stack.enter_context(patch.object(vesper.Selector, 'query', return_value={}))
        stack.enter_context(patch.object(session, 'spawn', side_effect=self.spawn))
        self.worker = None
        self.addCleanup(self.shutdown)

    def launch(self, nodes, proxy, selector):
        self.assertTrue(proxy)
        self.engine = subprocess.Popen(
            [sys.executable, '-u', '-c', 'import time; print("sing-box started"); time.sleep(30)'],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.engine.stdin.close()
        return self.engine

    def spawn(self):
        self.worker = threading.Thread(target=session.serve, daemon=True)
        self.worker.start()

    def shutdown(self):
        if self.worker:
            if self.worker.is_alive():
                try:
                    session.request('disconnect')
                except session.Error:
                    pass
            self.worker.join(2)
            self.assertFalse(self.worker.is_alive())

    def command(self, *args, code=0):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            result = cli.main(['--json', *args])
        self.assertEqual(result, code, out.getvalue())
        return json.loads(out.getvalue())

    def test_selection_and_consent(self):
        _, groups, codes = session.directory()
        for name in ('DE', 'de', 'GeRmaNy'):
            self.assertEqual(session.choose(name, groups, codes), 'Germany')
        self.assertEqual(session.choose('Automatic', groups, codes), 'Automatic')
        self.command('connect', 'unknown', '--proxy', code=2)
        self.doc['expires_at'] = time.time() - 30
        self.command('locations', code=4)
        self.assertTrue(self.command('locations', '--allow-expired')['locations'])
        self.doc['expires_at'] -= 86400
        self.command('refresh', '--allow-expired', code=4)

    def test_startup_poll(self):
        self.spawn()
        path = session.runtime() / 'control'
        for _ in range(100):
            if path.is_socket():
                break
            time.sleep(.01)
        self.command('status', code=3)
        self.assertTrue(path.is_socket())
        self.command('connect', '--proxy')
        self.command('disconnect')

    def test_lifecycle(self):
        self.command('status', code=3)
        connected = self.command('connect', 'de', '--proxy')
        self.assertEqual(connected['location'], 'Germany')
        self.assertEqual(connected['mode'], 'proxy')
        path = session.runtime() / 'control'
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.command('connect', '--proxy', code=3)
        # An independent process can attach after the first command has returned.
        result = subprocess.check_output([sys.executable, str(Path(cli.__file__)),
                                          'status', '--json'])
        self.assertEqual(json.loads(result)['location'], 'Germany')
        self.assertNotIn(b'password', result)
        first = self.engine
        self.assertEqual(self.command('reconnect')['location'], 'Germany')
        self.assertIsNotNone(first.poll())
        self.command('disconnect')
        self.assertFalse(path.exists())

    def test_concurrent_and_crash(self):
        self.command('connect', '--proxy')
        with (session.runtime() / 'command.lock').open('a') as lock:
            session.fcntl.flock(lock, session.fcntl.LOCK_EX)
            self.command('disconnect', code=3)
            self.assertEqual(self.command('status')['location'], 'Automatic')
        self.engine.kill()
        self.worker.join(2)
        self.command('status', code=3)

    def test_redaction_and_peer(self):
        with patch.object(vesper, 'directory', side_effect=ValueError('secret')):
            self.assertNotIn('secret', self.command('refresh', code=4)['error'])
        left, right = socket.socketpair()
        with left as sock, right, patch.object(os, 'getuid', return_value=-1):
            with self.assertRaises(session.Error):
                session.peer(sock)
        self.command('status', '--bad', code=2)

    def test_first_run(self):
        args = cli.parse(['status'])
        with patch.dict(os.environ, XDG_STATE_HOME=os.environ['XDG_RUNTIME_DIR']), \
                patch.object(cli, 'doctor', return_value=dict(python=True, resolver_integrated=False)) as check, \
                patch.object(sys, 'stdin', io.StringIO('\ny\n')) as stdin, \
                patch.object(stdin, 'isatty', return_value=True), \
                contextlib.redirect_stderr(io.StringIO()) as output:
            with self.assertRaises(session.Error):
                cli.first_run(args)
            self.assertIn('resolver_integrated check required', output.getvalue())
            self.assertIn('may still work', output.getvalue())
            self.assertIn('[y/N]', output.getvalue())
            self.assertNotIn('python', output.getvalue())
            cli.first_run(args)
            cli.first_run(args)
            self.assertEqual(check.call_count, 2)

    def test_first_run_required(self):
        with patch.dict(os.environ, XDG_STATE_HOME=os.environ['XDG_RUNTIME_DIR']), \
                patch.object(cli, 'doctor', return_value=dict(sing_box=False, python=True)) as check, \
                patch.object(sys, 'stdin', io.StringIO('n\n')) as stdin, \
                patch.object(stdin, 'isatty', return_value=True), \
                contextlib.redirect_stderr(io.StringIO()) as output:
            cli.first_run(cli.parse(['--json', 'status']))
            check.assert_not_called()
            with self.assertRaises(session.Error):
                cli.first_run(cli.parse(['connect']))
            self.assertIn('Fix these requirements', output.getvalue())
            self.assertEqual(cli.run(cli.parse(['doctor'])), check.return_value)

    def test_relocate_choices(self):
        first, second = (dict(server=[name, name, 'test'], delay_ms=delay)
                         for name, delay in [('Germany', 20), ('Canada', 50)])
        for current, target in [(first, second), (second, first)]:
            status = dict(server=current['server'], generation=1, mode='proxy')
            with patch.object(session, 'request', return_value=status) as request, \
                    patch.object(session, 'rank_servers', return_value=[first, second]), \
                    patch.object(cli, 'confirm', side_effect=[False, True]) as confirm, \
                    contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                args = cli.parse(['relocate'])
                cli.relocate(args)
                request.assert_called_once_with('status')
                self.assertEqual('next best' in confirm.call_args.args[0], current == first)
                cli.relocate(args)
                self.assertEqual(request.call_args.args, ('relocate',))
                self.assertEqual(request.call_args.kwargs['target'], target['server'])
                result = self.command('relocate')
                self.assertEqual(result['candidate'], target)
                self.assertEqual(confirm.call_count, 2)

    def test_relocate_worker(self):
        groups = vesper.groups(self.doc)
        labels = vesper.server_labels(self.doc, groups['Automatic'])
        tag = next(iter(labels))
        target = next(list(label) for label in labels.values() if label[0] != labels[tag][0])
        with patch.object(vesper.Selector, 'current', return_value=tag):
            self.command('connect', '--proxy')
            status = self.command('status')
            opts = dict(expected=list(labels[tag]), location=target[0], proxy=True, target=target)
            with self.assertRaises(session.Error):
                session.request('relocate', **opts, generation=0)
            self.assertIsNone(self.engine.poll())
            result = session.request('relocate', **opts, generation=status['generation'])
            self.assertEqual(result['server'], target)
            self.assertEqual(result['mode'], 'proxy')

    def test_expiry_flag_positions(self):
        for op in ('connect', 'reconnect', 'relocate', 'locations', 'refresh'):
            self.assertFalse(cli.parse([op]).allow_expired)
            for flag in ('--allow-expired', '--alow-expired'):
                for argv in ([flag, op], [op, flag]):
                    self.assertTrue(cli.parse(argv).allow_expired)
        for argv in (['connect', '--allow'], ['--allow-expired', 'status']):
            with self.assertRaises(session.Error):
                cli.parse(argv)
        for argv in (['connect', '--alow-expired'], ['--alow-expired', 'connect']):
            with patch.object(session, 'request', return_value={}) as request:
                self.command(*argv)
                self.assertTrue(request.call_args.kwargs['allow_expired'])
