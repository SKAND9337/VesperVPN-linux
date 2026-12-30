#!/usr/bin/python3
import os
import sys
import threading
import time
from pathlib import Path

import session

# The frozen Ubuntu OpenSSL defaults to /usr/lib/ssl, absent on Arch and Fedora.
# Use the distribution trust store in both the launcher and standalone worker.
if getattr(sys, 'frozen', False):
    for bundle in ('/etc/ssl/certs/ca-certificates.crt', '/etc/pki/tls/certs/ca-bundle.crt',
                   '/etc/ssl/cert.pem'):
        if Path(bundle).is_file():
            os.environ.setdefault('SSL_CERT_FILE', bundle)
            break

if __name__ == '__main__' and sys.argv[1:] == ['--session-worker']:
    session.main()
    sys.exit()

import gi
gi.require_version('Gtk', '4.0')
gi.require_version('Gdk', '4.0')
gi.require_version('Adw', '1')
from gi.repository import Adw, Gdk, GLib, Gtk, Pango

import desktop
import vesper

CENTER = Gtk.Align.CENTER
ASSETS = vesper.ROOT / 'app/assets'
PAGES = {'Home': 'go-home', 'Locations': 'web-browser', 'Customize': 'preferences-desktop-appearance',
         'Settings': 'preferences-system', 'Activity': 'view-list'}


def column(gap=9, **kwargs):
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=gap, **kwargs)


def row(*children, gap=12, **kwargs):
    box = Gtk.Box(spacing=gap, **kwargs)
    for child in children:
        box.append(child)
    return box


def text(value='', style='', **kwargs):
    return Gtk.Label(label=value, css_classes=style.split(), **kwargs)


def icon(name, size=21):
    return Gtk.Image(icon_name=name + '-symbolic', pixel_size=size)


def button(child, callback, style='', tooltip=None, **kwargs):
    widget = Gtk.Button(child=child, css_classes=style.split(), **kwargs)
    if tooltip:
        widget.set_tooltip_text(tooltip)
        widget.update_property([Gtk.AccessibleProperty.LABEL], [tooltip])
    widget.connect('clicked', lambda _: callback())
    return widget


def details(title, subtitle):
    box = column(3, hexpand=True)
    box.append(text(title, 'strong', xalign=0, ellipsize=Pango.EllipsizeMode.END))
    box.append(text(subtitle, 'small', xalign=0, wrap=True))
    return box


def mark(widget, name, enabled):
    (widget.add_css_class if enabled else widget.remove_css_class)(name)


class Client(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title='Vesper', default_width=1116,
                         default_height=920, css_classes=['vesper'])
        self.prefs = desktop.preferences()
        self.location = self.prefs['location'] if self.prefs['remember'] else 'Automatic'
        self.choices, self.flags, self.history = {}, {}, []
        self.live = self.polling = False
        self.server = None
        self.busy = self.stopping = self.proxy = False
        self.expires = 0
        self.nav, self.pages, self.compact = {}, {}, []
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE,
                               transition_duration=150, hexpand=True, css_classes=['canvas'])
        self.rail = self.build_rail()
        for name, build in zip(PAGES, (self.home, self.locations, self.customize,
                                       self.settings, self.activity)):
            self.page(name, build)
        shell = Adw.BreakpointBin(width_request=448, height_request=402)
        shell.set_child(row(self.rail, self.stack, gap=0))
        point = Adw.Breakpoint.new(Adw.BreakpointCondition.parse('max-width: 874px'))
        for widget in self.compact:
            point.add_setter(widget, 'visible', False)
        point.add_setter(self.rail, 'width-request', -1)
        shell.add_breakpoint(point)
        self.set_child(shell)
        self.apply_theme()
        self.navigate('Home')
        self.set_mode(False)
        self.connect('close-request', self.close_requested)
        self.timer = GLib.timeout_add(1000, self.tick)
        self.refresh()
        self.tick()

    def build_rail(self):
        rail = column(6, width_request=244, css_classes=['rail'])
        logo = Gtk.Image.new_from_file(str(ASSETS / 'branding/vesper_shield.png'))
        logo.set_pixel_size(37)
        brand = text('VESPER', 'brand')
        self.compact.append(brand)
        rail.append(row(logo, brand, margin_start=9, margin_bottom=28))
        for name, glyph in PAGES.items():
            if name == 'Activity':
                rail.append(Gtk.Box(vexpand=True))
            label = text(name)
            self.compact.append(label)
            item = button(row(icon(glyph), label, gap=15), lambda n=name: self.navigate(n),
                          'nav', name)
            self.nav[name] = item
            rail.append(item)
        return rail

    def page(self, name, build):
        box = column(18, margin_top=28, margin_bottom=28, margin_start=23, margin_end=23)
        header = row(text(name, 'heading', xalign=0, hexpand=True), margin_bottom=5)
        box.append(header)
        build(box, header)
        clamp = Adw.Clamp(maximum_size=713, tightening_threshold=586, child=box)
        page = Gtk.ScrolledWindow(child=clamp, hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.stack.add_named(page, name)
        self.pages[name] = page

    def navigate(self, name):
        for key, item in self.nav.items():
            mark(item, 'selected', key == name)
        self.stack.set_visible_child_name(name)
        self.pages[name].get_vadjustment().set_value(0)

    def home(self, box, header):
        self.badge = text('Offline', 'badge', valign=CENTER)
        header.append(self.badge)
        self.reload = button(icon('view-refresh', 18), self.refresh, 'refresh', 'Refresh servers')
        header.append(self.reload)
        self.modes = [button(row(icon(glyph, 18), text(label), halign=CENTER),
                             lambda index=i: self.set_mode(bool(index)))
                      for i, (glyph, label) in enumerate([('security-high', 'System VPN'),
                                                        ('network-server', 'Local proxy')])]
        box.append(row(*self.modes, homogeneous=True, gap=3, css_classes=['segments']))
        hero = column(6, valign=CENTER, vexpand=True, margin_top=7, margin_bottom=6)
        self.headline = text('Disconnected', 'hero')
        hero.append(self.headline)
        self.status = text('', 'muted', wrap=True, justify=Gtk.Justification.CENTER, selectable=False, focusable=False)
        hero.append(self.status)
        content = column(14, valign=CENTER, halign=CENTER)
        self.spinner = Gtk.Spinner(width_request=41, height_request=41, halign=CENTER)
        self.power = icon('system-shutdown', 46)
        self.action_label = text('CONNECT', 'power-label')
        for item in (self.power, self.spinner, self.action_label):
            content.append(item)
        self.action = button(content, self.toggle, 'orb', halign=CENTER,
                             margin_top=30, margin_bottom=28)
        hero.append(self.action)
        self.notice = text('', 'notice', wrap=True, justify=Gtk.Justification.CENTER)
        hero.append(self.notice)
        box.append(hero)
        self.destination = button(Gtk.Box(), lambda: self.navigate('Locations'), 'card')
        box.append(self.destination)
        stats = row(homogeneous=True, gap=0, css_classes=['card', 'stats'])
        self.values = []
        for label in ('SESSION', 'DOWN', 'UP'):
            cell = column(7, css_classes=['divider'] if self.values else [])
            cell.append(text(label, 'caption'))
            value = text('—', 'number')
            cell.append(value)
            self.values.append(value)
            stats.append(cell)
        box.append(stats)
        speed = button(row(icon('network-transmit-receive', 18), text('Speed Test'), halign=CENTER),
                       self.speed_test, 'tool', 'Open Speedtest in your browser')
        log = button(row(icon('view-list', 18), text('Activity'), halign=CENTER),
                     lambda: self.navigate('Activity'), 'tool')
        box.append(row(speed, log, homogeneous=True))
        box.append(text('Public exit servers  ·  No kill switch', 'small'))

    def locations(self, box, header):
        self.summary = text('', 'small')
        header.append(self.summary)
        self.search = Gtk.SearchEntry(placeholder_text='Search countries')
        self.search.connect('search-changed', lambda *_: self.list_locations())
        box.append(self.search)
        self.lock_note = text('Disconnect to change location.', 'muted')
        box.append(self.lock_note)
        self.countries = column()
        box.append(self.countries)

    def location_row(self, name, home=False):
        nodes = self.choices.get(name, 0)
        count = f'{nodes} server' + ('' if nodes == 1 else 's')
        auto = name == 'Automatic'
        subtitle = ('Lowest latency  ·  ' if auto else '') + count if nodes else 'No servers loaded'
        glyph = icon('web-browser', 26) if auto else text(self.flags.get(name, ''), 'country')
        end = icon('go-next', 18) if home else icon('object-select', 18) if name == self.location else Gtk.Box()
        return row(glyph, details(name, subtitle), end, gap=17)

    def list_locations(self):
        while child := self.countries.get_first_child():
            self.countries.remove(child)
        query = self.search.get_text().strip().casefold()
        for name in self.choices:
            if query not in name.casefold():
                continue
            item = button(self.location_row(name), lambda n=name: self.select(n), 'card location')
            mark(item, 'selected', name == self.location)
            self.countries.append(item)
        if not self.countries.get_first_child():
            self.countries.append(text('No matching countries' if self.choices else 'No servers loaded',
                                       'muted', margin_top=23))

    def select(self, name):
        self.location = name
        if self.prefs['remember']:
            self.preference('location', name)
        self.destination.set_child(self.location_row(name, True))
        self.list_locations()
        self.navigate('Home')

    def customize(self, box, header):
        for key, title, note in [
                ('light', 'Studio White', 'Use the light palette instead of Obsidian.'),
                ('megabits', 'Megabits per second', 'Turn off to show rates in MB/s.'),
                ('remember', 'Remember location', 'Restore the selected country when Vesper opens.')]:
            switch = Gtk.Switch(active=self.prefs[key], valign=CENTER)
            switch.update_property([Gtk.AccessibleProperty.LABEL], [title])
            switch.connect('notify::active', lambda widget, _, k=key: self.preference(k, widget.get_active()))
            box.append(row(details(title, note), switch, css_classes=['card']))

    def preference(self, key, value):
        self.prefs[key] = value
        if key == 'light':
            self.apply_theme()
        if key == 'remember':
            self.prefs['location'] = self.location if value else 'Automatic'
        try:
            desktop.save(self.prefs)
        except OSError:
            self.log('Could not save preferences.')

    def apply_theme(self):
        light = self.prefs['light']
        mark(self, 'light', light)
        Adw.StyleManager.get_default().set_color_scheme(
            Adw.ColorScheme.FORCE_LIGHT if light else Adw.ColorScheme.FORCE_DARK)

    def settings(self, box, header):
        self.directory_status = text('', 'small', wrap=True, xalign=0)
        block = column(7, hexpand=True)
        block.append(text('Server directory', 'strong', xalign=0))
        block.append(self.directory_status)
        self.retry = button(icon('view-refresh'), self.refresh, 'tool', 'Refresh servers', valign=CENTER)
        box.append(row(block, self.retry, css_classes=['card']))
        box.append(row(details('System VPN', 'Routes device traffic through vesper0 using sing-box and gVisor. Requires authorization.'),
                       css_classes=['card']))
        copy = button(icon('edit-copy'), self.copy_proxy, 'tool', 'Copy proxy address', valign=CENTER)
        box.append(row(details('Local proxy', '127.0.0.1:10808 · HTTP and SOCKS5. Configure individual apps to use this address.'),
                       copy, css_classes=['card']))
        box.append(row(details('Privacy', 'Public exits can see unencrypted traffic. There is no kill switch. If the tunnel stops, normal routing can resume.'),
                       css_classes=['card']))
        self.feedback = text('', 'small')
        box.append(self.feedback)

    def copy_proxy(self):
        self.get_clipboard().set('127.0.0.1:10808')
        self.feedback.set_text('Proxy address copied')

    def speed_test(self):
        def opened(launcher, result):
            try:
                launcher.launch_finish(result)
            except GLib.Error:
                self.log('Could not open speedtest.net')
                self.navigate('Activity')
        Gtk.UriLauncher.new('https://www.speedtest.net/').launch(self, None, opened)

    def activity(self, box, header):
        header.append(button(text('Clear'), self.clear, 'tool'))
        box.append(text('Session events stay in memory until you close Vesper.', 'muted',
                        xalign=0, wrap=True))
        self.events = column(9)
        box.append(self.events)

    def clear(self):
        while item := self.events.get_first_child():
            self.events.remove(item)
        self.history.clear()

    def log(self, message):
        event = row(text(time.strftime('%H:%M:%S'), 'number muted'),
                    text(message, wrap=True, xalign=0, hexpand=True), css_classes=['card'])
        self.events.prepend(event)
        self.history.append(event)
        if len(self.history) > 40:
            self.events.remove(self.history.pop(0))

    def set_mode(self, proxy):
        self.proxy = proxy
        for index, widget in enumerate(self.modes):
            mark(widget, 'selected', index == proxy)
        self.idle_status()

    def idle_status(self):
        self.headline.set_text('Disconnected')
        self.status.set_text('Only apps configured for 127.0.0.1:10808' if self.proxy
                             else 'System VPN  ·  gVisor')

    def controls(self):
        free = not self.busy and not self.live
        for widget in (*self.modes, self.reload, self.retry):
            widget.set_sensitive(free)
        self.countries.set_sensitive(free)
        self.lock_note.set_visible(not free)
        self.action.set_sensitive((self.live or bool(self.choices)) and not self.busy)
        live = self.live
        for widget in (self.action, self.badge):
            mark(widget, 'live', live)
        self.spinner.set_visible(self.busy)
        self.spinner.set_spinning(self.busy)
        self.power.set_visible(not self.busy)
        action = 'Disconnect' if self.live else 'Connect'
        if self.busy:
            action = 'Stopping' if self.stopping else 'Starting' if self.launching else 'Loading'
        self.action_label.set_text(action.upper())
        self.action.update_property([Gtk.AccessibleProperty.LABEL], [action])
        self.badge.set_text(('Proxy active' if self.proxy else 'VPN active') if live else
                            action if self.busy else 'Offline')

    launching = False

    def refresh(self):
        self.busy = True
        self.log('Checking server directory')
        self.notice.set_text('Checking directory signature…')
        self.directory_status.set_text('Refreshing…')
        self.controls()

        def worker():
            try:
                doc = vesper.directory()
                flags = {loc['country_name']: desktop.flag(loc.get('country_code', ''))
                         for loc in doc['locations']}
                choices = {name: len(nodes) for name, nodes in vesper.groups(doc).items()}
                GLib.idle_add(self.loaded, choices, flags, doc['expires_at'], '')
            except Exception:
                GLib.idle_add(self.loaded, {}, {}, 0, 'Directory unavailable')

        threading.Thread(target=worker, daemon=True).start()

    def loaded(self, choices, flags, expires, error):
        self.busy = self.launching or self.stopping
        if not self.live:
            self.idle_status()
        if choices:
            self.choices, self.flags, self.expires = choices, flags, expires
            self.log(f"Verified directory · {choices['Automatic']} servers")
        else:
            self.log('Directory refresh failed')
            if time.time() >= self.expires + vesper.STALE_LIMIT:
                self.choices = {}
        if not self.live and self.location not in self.choices:
            self.location = 'Automatic'
        self.show_server()
        self.summary.set_text(f"{self.choices.get('Automatic', 0)} servers")
        self.list_locations()
        self.directory_notice()
        if error:
            self.notice.set_text('Refresh failed · ' + error[:150])
            self.directory_status.set_text(self.notice.get_text())
        self.controls()

    def directory_notice(self):
        self.stale = time.time() >= self.expires
        stamp = time.strftime('%d %b, %H:%M', time.localtime(self.expires))
        if not self.choices:
            notice = 'No servers available. Refresh to retry.'
        elif self.stale:
            notice = f'Server list expired {stamp}  ·  Refresh for the latest checks'
        else:
            notice = f'Directory verified  ·  Valid until {stamp}'
        self.directory_status.set_text(notice)
        self.notice.set_text(notice)
        mark(self.notice, 'warning', self.stale)

    def toggle(self):
        if self.live:
            self.stop()
        elif time.time() >= self.expires + vesper.STALE_LIMIT:
            self.refresh()
        elif time.time() >= self.expires:
            dialog = Gtk.AlertDialog(message='Use the expired server list?', modal=True,
                                     detail='Vesper signed this list for six hours. The signature is valid, but the server checks are out of date. Some servers may no longer work.',
                                     buttons=['Cancel', 'Connect with expired list'],
                                     cancel_button=0, default_button=0)
            dialog.choose(self, None, self.confirm)
        else:
            self.start()

    def confirm(self, dialog, result):
        try:
            if dialog.choose_finish(result) == 1:
                self.start(allow_expired=True)
        except GLib.Error:
            pass

    def start(self, allow_expired=False):
        self.launching = True
        self.headline.set_text('Connecting')
        self.status.set_text('Checking directory and starting session…')
        self.command('connect', location=self.location, proxy=self.proxy,
                     allow_expired=allow_expired)

    def stop(self):
        self.stopping = True
        self.headline.set_text('Disconnecting')
        self.command('disconnect')

    def command(self, op, **options):
        self.busy = True
        self.controls()
        self.query(op, **options)

    def query(self, op, **options):
        def worker():
            try:
                snapshot = session.request(op, **options)
                error = ''
            except session.Error as exc:
                snapshot = None
                error = '' if op == 'status' and exc.code == 3 else str(exc)
            except Exception:
                snapshot, error = None, 'Session service unavailable. Run vspr doctor.'
            GLib.idle_add(self.update_session, op, snapshot, error)

        threading.Thread(target=worker, daemon=True).start()

    def tick(self):
        if not self.polling and not (self.launching or self.stopping):
            self.polling = True
            self.query('status')
        if self.choices and not self.busy and not self.stale and time.time() >= self.expires:
            self.directory_notice()
        return True

    def update_session(self, op, snapshot, error):
        if op == 'status':
            self.polling = False
            if self.launching or self.stopping or error:
                return
        else:
            self.busy = self.launching = self.stopping = False
        if error:
            self.headline.set_text('Session command failed')
            self.status.set_text(error)
            self.log(error)
        elif snapshot and snapshot['state'] == 'connected':
            changed = not self.live or self.location != snapshot['location'] or (
                self.proxy != (snapshot['mode'] == 'proxy'))
            self.busy = False
            self.live = True
            self.location = snapshot['location']
            if changed:
                self.set_mode(snapshot['mode'] == 'proxy')
                self.list_locations()
                self.log(f'Connected · {self.location}')
            self.headline.set_text('Proxy running' if self.proxy else 'Connected')
            self.status.set_text('127.0.0.1:10808  ·  HTTP and SOCKS5' if self.proxy
                                 else f'System VPN  ·  {self.location}')
            self.notice.set_text('Closing keeps this session running. Use the power button or vspr disconnect to stop it.')
            self.values[0].set_text(desktop.duration(snapshot['uptime']))
            speeds = (snapshot['download_Bps'], snapshot['upload_Bps'])
            for widget, rate in zip(self.values[1:], speeds):
                value = '—' if rate is None else desktop.format_rate(rate, self.prefs['megabits'])
                widget.set_text(value)
            server = snapshot['server']
            if changed or server != self.server:
                self.server = server
                self.show_server()
        elif self.live or op == 'disconnect':
            self.live = False
            self.server = None
            self.idle_status()
            self.log('Disconnected')
            self.show_server()
            for value in self.values:
                value.set_text('—')
            self.directory_notice()
        self.controls()

    def show_server(self):
        if not self.server:
            self.destination.set_tooltip_text(None)
            self.destination.set_child(self.location_row(self.location, True))
            return
        country, place, endpoint = self.server
        glyph = text(self.flags.get(country, ''), 'country')
        self.destination.set_child(row(glyph, details(place, endpoint), icon('go-next'), gap=17))
        self.destination.set_tooltip_text(f'Selected server · {place} · {endpoint}')

    def close_requested(self, *_):
        GLib.source_remove(self.timer)
        return False


def activate(app):
    if not app.get_active_window():
        Adw.init()
        css = Gtk.CssProvider()
        css.load_from_path(str(Path(__file__).resolve().with_name('style.css')))
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        Client(app).present()
    else:
        app.get_active_window().present()


if __name__ == '__main__':
    desktop.load_fonts(ASSETS / 'fonts')
    app = Gtk.Application(application_id='io.vesper.Personal')
    app.connect('activate', activate)
    app.run()
