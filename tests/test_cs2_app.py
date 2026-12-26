"""Перевірити запуск CS2 без справжнього Steam."""
import json
import os
import plistlib
import subprocess
import tempfile
import unittest
from pathlib import Path


class CS2App(unittest.TestCase):
    def test_cs2_only(self):
        with tempfile.TemporaryDirectory(prefix='CS2 test ') as folder:
            home = Path(folder)
            lab = home / 'wine-work/cs2-lab'
            wine = lab / 'dxmt/bin/wine'
            prefix = lab / 'prefix'
            steam = prefix / 'drive_c/Program Files (x86)/Steam/steam.exe'
            steam.parent.mkdir(parents=True)
            steam.touch()
            wine.parent.mkdir(parents=True)
            wine.write_text("""#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
Path(os.environ['HOME'], 'result').write_text(json.dumps([
    os.environ['WINEPREFIX'], os.getenv('WINE_CS_FRAMES'), os.environ['WINEDEBUG'], os.getenv('DXMT_CONFIG'), sys.argv[1:]]))
""")
            wine.chmod(0o700)
            app = home / 'CS2 Wine.app'
            repo = Path(__file__).resolve().parents[1]
            subprocess.run(['sh', repo / 'scripts/build-steam-app.sh', app, wine, prefix, '--cs2'], check=True)
            info = plistlib.loads((app / 'Contents/Info.plist').read_bytes())
            self.assertEqual(info['CFBundleIdentifier'], 'local.cs2.steam-wine')
            subprocess.run([app / 'Contents/MacOS/SteamWine'], check=True, timeout=15,
                           env=dict(os.environ, HOME=folder, WINE_CS_FRAMES='1'))
            self.assertEqual(json.loads((home / 'result').read_text()), [
                str(prefix), None, '-all', '[cs2.exe];d3d11.preferredMaxFrameRate = 120',
                [r'C:\Program Files (x86)\Steam\steam.exe', '-cef-disable-gpu', '-silent', '-applaunch',
                 '730', '-windowed', '-noborder', '-w', '1920', '-h', '1080'],
            ])

    def test_unified_library(self):
        with tempfile.TemporaryDirectory(prefix='Steam unified ') as folder:
            home = Path(folder)
            prefix = home / 'prefix'
            steam = prefix / 'drive_c/Program Files (x86)/Steam/steam.exe'
            steam.parent.mkdir(parents=True)
            steam.touch()
            wine = home / 'wine'
            wine.write_text("""#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
keys = ['WINEPREFIX', 'WINE_CS_FRAMES', 'DXMT_CONFIG', 'WINE_CS_GL_BATCH',
        'WINE_CS_GL_STREAM', 'WINE_CS_GL_INDEXED', 'WINE_CS_GL_STATE', 'WINE_CS_GL_THREAD']
Path(os.environ['HOME'], 'result').write_text(json.dumps([[os.getenv(k) for k in keys], sys.argv[1:]]))
""")
            wine.chmod(0o700)
            app = home / 'Steam Wine.app'
            repo = Path(__file__).resolve().parents[1]
            subprocess.run(['sh', repo / 'scripts/build-steam-app.sh', app, wine, prefix, '--unified'], check=True)
            subprocess.run([app / 'Contents/MacOS/SteamWine'], check=True, timeout=15,
                           env=dict(os.environ, HOME=folder, WINE_CS_FRAMES='1', DXMT_CONFIG='old'))
            self.assertEqual(json.loads((home / 'result').read_text()), [
                [str(prefix), None, '[cs2.exe];d3d11.preferredMaxFrameRate = 120', '1', '1', '1', '1', '1'],
                [r'C:\Program Files (x86)\Steam\steam.exe', '-cef-disable-gpu'],
            ])
            info = plistlib.loads((app / 'Contents/Info.plist').read_bytes())
            self.assertEqual(info['CFBundleIdentifier'], 'local.csmac.steam-unified')

    def test_unified_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / 'Desktop').mkdir()
            wine = home / 'wine'
            wine.touch(mode=0o700)
            prefix = home / 'prefix'
            steam = prefix / 'drive_c/Program Files (x86)/Steam/steam.exe'
            steam.parent.mkdir(parents=True)
            steam.touch()
            repo = Path(__file__).resolve().parents[1]
            subprocess.run(['sh', repo / 'scripts/install-steam-app.sh', wine, prefix, '--unified'],
                           env=dict(os.environ, HOME=tmp), check=True)
            app = home / 'Desktop/Steam Wine.app'
            info = plistlib.loads((app / 'Contents/Info.plist').read_bytes())
            self.assertEqual(info['CFBundleIdentifier'], 'local.csmac.steam-unified')
