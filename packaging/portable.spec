# PyInstaller resolves relative input paths from this specification's directory.
analysis = Analysis(
    ['../linux/client.py'],
    datas=[('../linux/style.css', '.')],
    hiddenimports=['gi.repository.Adw'],
    hookspath=[SPECPATH + '/hooks'],
    hooksconfig={'gi': {'module-versions': {'Gtk': '4.0', 'Gdk': '4.0', 'Gsk': '4.0'}}},
)
archive = PYZ(analysis.pure)
binary = EXE(
    archive, analysis.scripts, [], exclude_binaries=True, name='vesper-vpn',
    contents_directory='linux',
)
bundle = COLLECT(binary, analysis.binaries, analysis.datas, name='vesper-vpn')
