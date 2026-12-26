import json
import os
import plistlib
import subprocess
import tempfile
import unittest
from pathlib import Path


class SteamAppTests(unittest.TestCase):
    def test_steam_only(self):
        repo = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory(prefix='Steam Wine ') as directory:
            home = Path(directory)
            app = home / 'Steam Wine.app'
            subprocess.run(['sh', str(repo / 'scripts/build-steam-app.sh'), str(app)], check=True)
            contents = app / 'Contents'
            info = plistlib.loads((contents / 'Info.plist').read_bytes())
            self.assertEqual(info['CFBundlePackageType'], 'APPL')
            binary = contents / 'MacOS' / info['CFBundleExecutable']
            subprocess.run(['codesign', '--verify', '--strict', str(app)], check=True)
            prefix = home / 'wine-work/steam-dev-11'
            steam = prefix / 'drive_c/Program Files (x86)/Steam/steam.exe'
            steam.parent.mkdir(parents=True)
            steam.touch()
            wine = home / 'wine-work/wine-dev-11-r2/build/wine'
            wine.parent.mkdir(parents=True)
            wine.write_text("""#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
Path(os.environ['HOME'], 'result.json').write_text(json.dumps([
    os.environ['WINE_CS_STEAM_GPU'], os.environ['WINEDEBUG'], os.environ['WINEPREFIX'],
    os.getenv('WINE_CS_FRAMES'), os.getenv('WINE_CS_GL_STATE'), os.getenv('WINE_CS_GL_INDEXED'),
    os.getenv('WINE_CS_GL_BATCH'), os.getenv('WINE_CS_GL_STREAM'), os.environ['WINEDLLOVERRIDES'], os.getenv('DXMT_CONFIG'), sys.argv[1:]]))
""")
            wine.chmod(0o700)
            subprocess.run([str(binary)], env=dict(os.environ, WINE_CS_FRAMES='1', WINE_CS_GL_STATE='0',
                                                  WINE_CS_GL_INDEXED='0', HOME=directory), check=True, timeout=15)
            self.assertEqual(json.loads((home / 'result.json').read_text()), [
                '1', '-all', str(prefix), None, '1', '1', '1', '1', 'mscoree,mshtml,gameoverlayrenderer=', os.getenv('DXMT_CONFIG'),
                [r'C:\Program Files (x86)\Steam\steam.exe', '-cef-disable-gpu'],
            ])

            self.assertEqual(info['CFBundleShortVersionString'], '1.1.5')
            self.assertEqual(info['CFBundleVersion'], '15')

    def test_fps_app(self):
        repo = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory(prefix='CS FPS ') as name:
            home = Path(name)
            wine = home / 'wine'
            prefix = home / 'prefix'
            steam = prefix / 'drive_c/Program Files (x86)/Steam/steam.exe'
            steam.parent.mkdir(parents=True)
            steam.touch()
            wine.write_text("""#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
flags = ['WINE_CS_FRAMES', 'WINE_CS_SPACE', 'WINE_CS_GL_THREAD', 'WINE_CS_GL_INDEXED', 'WINE_CS_GL_STATE', 'WINE_CS_GL_BATCH', 'WINE_CS_GL_STREAM', 'WINEDEBUG', 'DXMT_CONFIG']
Path(os.environ['HOME'], 'result').write_text(json.dumps([[os.getenv(k) for k in flags], sys.argv[1:]]))
""")
            wine.chmod(0o700)
            app = home / 'Steam Wine FPS.app'
            subprocess.run(['sh', str(repo / 'scripts/build-steam-app.sh'), str(app),
                            str(wine), str(prefix), '--fps-test'], check=True)
            info = plistlib.loads((app / 'Contents/Info.plist').read_bytes())
            self.assertEqual(info['CFBundleIdentifier'], 'local.cs16.steam-wine-fps')
            subprocess.run([str(app / 'Contents/MacOS/SteamWine')], check=True, timeout=15,
                           env=dict(os.environ, HOME=name))
            self.assertEqual(json.loads((home / 'result').read_text()), [
                ['1', '1', '1', '1', '1', '1', '1', '-all', os.getenv('DXMT_CONFIG')],
                [r'C:\Program Files (x86)\Steam\steam.exe', '-cef-disable-gpu', '-applaunch', '10'],
            ])

    def test_install_custom_paths(self):
        repo = Path(__file__).resolve().parents[1]
        installer = repo / 'scripts/install-steam-app.sh'
        self.assertTrue(installer.is_file(), 'Немає інсталятора')
        with tempfile.TemporaryDirectory(prefix='Steam install ') as directory:
            home = Path(directory)
            (home / 'Desktop').mkdir()
            shortcut = home / 'Desktop/Steam Wine.app'
            wine = home / 'local build/wine'
            wine.parent.mkdir()
            prefix = home / 'my prefix'
            steam = prefix / 'drive_c/Program Files (x86)/Steam/steam.exe'
            steam.parent.mkdir(parents=True)
            steam.touch()
            wine.write_text('#!/bin/sh\nprintf "%s" "$WINEPREFIX" > "$HOME/prefix-used"\n')
            wine.chmod(0o700)
            args = ['sh', str(installer), str(wine), str(prefix)]
            env = dict(os.environ, HOME=directory)
            subprocess.run(args, env=env, check=True)
            app = home / 'Applications/Steam Wine.app'
            self.assertTrue(shortcut.is_symlink())
            self.assertTrue(shortcut.samefile(app))
            subprocess.run([str(shortcut / 'Contents/MacOS/SteamWine')], env=env,
                           check=True, timeout=15)
            self.assertEqual((home / 'prefix-used').read_text(), str(prefix))
            self.assertNotEqual(subprocess.run(args, env=env, capture_output=True).returncode, 0)
            self.assertTrue(shortcut.samefile(app))
