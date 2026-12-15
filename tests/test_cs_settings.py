import re
import unittest
from pathlib import Path


class CounterStrikeSettings(unittest.TestCase):
    def test_display_profile(self):
        path = Path(__file__).resolve().parents[1] / 'config/cstrike/userconfig.cfg'
        self.assertTrue(path.is_file(), 'Відсутній профіль CS 1.6')
        settings = {}
        for line in path.read_text().splitlines():
            match = re.fullmatch(r'([a-z_]+) "([0-9]+)"', line)
            self.assertIsNotNone(match, line)
            key, value = match.groups()
            self.assertNotIn(key, settings)
            settings[key] = int(value)
        self.assertEqual(settings, {
            'gl_vsync': 0, 'm_rawinput': 1, 'cl_showfps': 1,
            'fps_override': 1, 'fps_max': 120,
        })

    def test_launch_command(self):
        import json
        import os
        import subprocess
        import tempfile

        script = Path(__file__).resolve().parents[1] / 'scripts/cs16.sh'
        self.assertTrue(script.is_file(), 'Немає команди запуску CS 1.6')
        with tempfile.TemporaryDirectory(prefix='home cs ') as home:
            wine = Path(home) / 'wine-work/wine-dev-11-r2/build/wine'
            wine.parent.mkdir(parents=True)
            wine.write_text("""#!/usr/bin/env python3
import json, os, sys
print(json.dumps([os.environ['WINEPREFIX'], os.environ['WINE_CS_STEAM_GPU'],
                  os.getenv('WINE_CS_FRAMES'), os.getenv('WINE_CS_GL_BATCH'), os.getenv('WINE_CS_GL_STREAM'), os.getenv('WINE_CS_GL_INDEXED'), os.getenv('WINE_CS_GL_STATE'), os.environ['WINEDLLOVERRIDES'], sys.argv[1:]]))
""")
            wine.chmod(0o700)
            result = subprocess.run(['/bin/sh', str(script)], env=dict(os.environ, WINE_CS_FRAMES='1', HOME=home),
                                    check=True, text=True, capture_output=True)
            self.assertEqual(json.loads(result.stdout), [
                home + '/wine-work/steam-dev-11', '1', None, '1', '1', '1', '1', 'mscoree,mshtml,gameoverlayrenderer=',
                [r'C:\Program Files (x86)\Steam\steam.exe', '-cef-disable-gpu', '-applaunch', '10'],
            ])
            current = Path(home) / 'wine-work/wine-current/bin/wine'
            current.parent.mkdir(parents=True)
            current.write_text('#!/bin/sh\nprintf "%s" "$WINEPREFIX"\n')
            current.chmod(0o700)
            result = subprocess.run(['/bin/sh', str(script)], env=dict(os.environ, WINE_CS_FRAMES='1', HOME=home),
                                    check=True, text=True, capture_output=True)
            self.assertEqual(result.stdout, home + '/wine-work/steam-dev-11')
