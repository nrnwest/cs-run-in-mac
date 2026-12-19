import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts import release


class SteamDock(unittest.TestCase):
    def test_only_steam_helper_is_accessory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            spec = release.unified_wine(root / 'series')
            driver = 'dlls/winemac.drv'
            subprocess.run(['tar', 'xf', release.ROOT / spec['archive'],
                            'wine-11.0/' + driver], cwd=root, check=True)
            source = root / 'wine-11.0'
            for patch in spec['patches']:
                subprocess.run(['git', 'apply', '--include=' + driver + '/*',
                                root / 'series' / patch['file']], cwd=source, check=True)
            main = (source / driver / 'macdrv_main.c').read_text()
            cocoa = (source / driver / 'cocoa_app.m').read_text()
            self.assertIn('steam_web_helper = !wcsicmp(appname, u"steamwebhelper.exe");', main)
            method = cocoa.split('transformProcessToForeground:(BOOL)activateIfTransformed', 1)[1]
            method = method.split('\n    }', 1)[0]
            self.assertIn('steam_web_helper ? NSApplicationActivationPolicyAccessory', method)
            self.assertIn(': NSApplicationActivationPolicyRegular;', method)
            self.assertIn('[NSApp setActivationPolicy:policy]', method)
            self.assertNotIn('[NSApp setActivationPolicy:NSApplicationActivationPolicyRegular]', method)
            self.assertIn('[self tryToActivateIgnoringOtherApps:YES]', method)
