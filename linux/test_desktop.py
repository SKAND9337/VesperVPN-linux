import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch, Mock

import client
from client import Gtk, Gdk, Adw, GLib
import desktop
import vesper


class Presentation(unittest.TestCase):
    def test_preferences(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'nested' / 'desktop.json'
            prefs = desktop.preferences(path)
            self.assertEqual(prefs, desktop.DEFAULTS)
            prefs.update(light=True, location='Germany')
            desktop.save(prefs, path)
            self.assertEqual(desktop.preferences(path), prefs)
            path.write_text('{"light": 2, "location": false}')
            self.assertEqual(desktop.preferences(path), desktop.DEFAULTS)
            path.write_text('bad json')
            self.assertEqual(desktop.preferences(path), desktop.DEFAULTS)

    def test_directory_labels(self):
        doc = json.loads((client.ASSETS / 'directory/manifest.json').read_bytes())
        nodes = vesper.groups(doc)['Automatic']
        labels = desktop.server_labels(doc, nodes)
        self.assertEqual(len(labels), len(nodes))
        for node in nodes:
            country, place, endpoint = labels[node['tag']]
            self.assertIn(country, place)
            self.assertIn(node['server'], endpoint)
            self.assertTrue(endpoint.endswith(':' + str(node['server_port'])))
            self.assertNotIn(node.get('password', 'absent'), endpoint)

    def test_session(self):
        self.assertEqual(desktop.duration(3701), '01:01:41')
        self.assertEqual(desktop.flag('de'), '🇩🇪')
        self.assertEqual(desktop.flag('abc'), '')
        for scale, values in ((True, ('8.00 Mbps', '4.00 Mbps')),
                              (False, ('1.00 MB/s', '0.50 MB/s'))):
            self.assertEqual(desktop.rates((10, 0), (2000010, 1000000), 2, scale), values)
        self.assertEqual(desktop.rates(None, (1, 1), 1, False), ('—', '—'))
        self.assertEqual(desktop.rates((2, 1), (1, 1), 1, True), ('—', '—'))

    def test_assets(self):
        desktop.load_fonts(client.ASSETS / 'fonts')
        css = Gtk.CssProvider()
        errors = []
        css.connect('parsing-error', lambda _, section, error: errors.append(str(error)))
        css.load_from_path(str(Path(__file__).with_name('style.css')))
        self.assertEqual(errors, [])
        self.assertTrue((client.ASSETS / 'branding/vesper_shield.png').is_file())
        self.assertIsNotNone(Adw.BreakpointCondition.parse('max-width: 874px'))

    @unittest.skipUnless(Gdk.Display.get_default(), 'Requires GTK display')
    def test_window(self):
        app = Gtk.Application()
        app.register()
        directory = json.loads((client.ASSETS / 'directory/manifest.json').read_bytes())
        choices = vesper.groups(directory)
        with patch.object(client.Client, 'refresh'), patch.object(desktop, 'save'), \
                patch.object(desktop, 'preferences', return_value=desktop.DEFAULTS.copy()), \
                patch.object(vesper, 'launch', side_effect=AssertionError('No live connections')):
            client.activate(app)
            win = app.get_active_window() or app.get_windows()[0]
            try:
                servers = desktop.server_labels(directory, choices['Automatic'])
                win.loaded(choices, {}, time.time() + 3600, '', servers)
                self.assertFalse(win.status.get_selectable())
                self.assertFalse(win.status.get_focusable())
                self.assertEqual(win.power.get_pixel_size(), 46)
                for page in client.PAGES:
                    win.navigate(page)
                    self.assertEqual(win.stack.get_visible_child_name(), page)
                win.search.set_text('germany')
                win.list_locations()
                self.assertIsNotNone(win.countries.get_first_child())
                win.select('Germany')
                win.preference('light', True)
                self.assertTrue(win.has_css_class('light'))
                self.assertLess(win.headline.get_color().red, 0.2)
                self.assertLess(win.action_label.get_color().red, 0.2)
                self.assertGreater(win.modes[0].get_child().get_last_child().get_color().red, 0.9)
                for proxy in (False, True):
                    win.set_mode(proxy)
                    proc = Mock()
                    win.started(proc)
                    win.active()
                    win.tick()
                    for tag in list(servers)[:2]:
                        win.show_server(proc, tag)
                        self.assertIn(servers[tag][2], win.destination.get_tooltip_text())
                    win.show_server(Mock(), None)
                    self.assertIsNotNone(win.destination.get_tooltip_text())
                    self.assertTrue(win.action.has_css_class('live'))
                    self.assertGreater(win.action_label.get_color().red, 0.9)
                    win.stop()
                    if proxy:
                        proc.terminate.assert_called_once()
                    else:
                        proc.stdin.close.assert_called_once()
                    win.done('')
                    self.assertIsNone(win.destination.get_tooltip_text())
                    self.assertTrue(win.action.get_sensitive())
                win.loaded(choices, {}, time.time() - 1, '')
                self.assertTrue(win.stale)
                win.clear()
                self.assertFalse(win.history)
            finally:
                GLib.source_remove(win.timer)
                win.destroy()
