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
    os.getenv('WINE_CS_GL_BATCH'), os.getenv('WINE_CS_GL_STREAM'), os.environ['WINEDLLOVERRIDES'], sys.argv[1:]]))
""")
            wine.chmod(0o700)
            subprocess.run([str(binary)], env=dict(os.environ, HOME=directory), check=True, timeout=15)
            self.assertEqual(json.loads((home / 'result.json').read_text()), [
                '1', '-all', str(prefix), '1', '1', 'mscoree,mshtml,gameoverlayrenderer=',
                [r'C:\Program Files (x86)\Steam\steam.exe', '-cef-disable-gpu'],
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
