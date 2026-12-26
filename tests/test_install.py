import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class InstallTests(unittest.TestCase):
    def test_offline(self):
        with tempfile.TemporaryDirectory() as home:
            result = subprocess.run(['sh', 'install.sh', '--verify'], cwd=ROOT, text=True,
                                    capture_output=True, env=dict(os.environ, HOME=home))
            self.assertEqual(result.returncode, 0, result.stderr)
            for name in ('wine', 'freetype', 'gmp', 'nettle', 'libtasn1', 'gnutls', 'dxmt', 'llvm-project', 'directx', 'meson', 'ninja'):
                self.assertIn(name, result.stdout)
            self.assertFalse((Path(home) / '.cs-run-in-mac').exists())

    def test_corrupted_dependency(self):
        from scripts import install
        spec = json.loads((ROOT / 'sources.lock').read_text())['freetype']
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            install.verify_dependency(dict(spec, sha256='0'*64))
        with self.assertRaisesRegex(ValueError, 'відбиток'):
            install.verify_dependency(dict(spec, fingerprint='0'*40))

    def test_reject_sudo(self):
        result = subprocess.run(['sh', 'install.sh', '--verify'], cwd=ROOT,
                                env=dict(os.environ, SUDO_USER='other'), text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('sudo', result.stderr)

    def test_prefix(self):
        from scripts import install
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prefix = root / 'prefix'
            drives = prefix / 'dosdevices'
            drives.mkdir(parents=True)
            profile = prefix / 'drive_c/users/user'
            profile.mkdir(parents=True)
            (drives / 'c:').symlink_to('../drive_c')
            (drives / 'z:').symlink_to('/')
            (drives / 'd:').symlink_to('/Volumes/Test')
            (profile / 'Documents').symlink_to(root)
            install.limit_drives(prefix)
            self.assertEqual(list(drives.iterdir()), [drives / 'c:'])
            self.assertTrue((profile / 'Documents').is_dir())
            self.assertFalse((profile / 'Documents').is_symlink())

    def test_bad_steam(self):
        from scripts import install
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'SteamSetup.exe'
            path.write_bytes(b'wrong')
            with patch('subprocess.run') as run, self.assertRaisesRegex(ValueError, 'SHA-256'):
                install.verify_steam(path, json.loads((ROOT / 'sources.lock').read_text())['steam_installer'])
            run.assert_not_called()

    def test_build_and_resume(self):
        from scripts import install
        from argparse import Namespace
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            run = base / 'wine-build-test'
            (run / 'build').mkdir(parents=True)
            binary = run / 'build/wine'
            binary.touch(mode=0o700)
            args = Namespace(deps_only=False, build_only=True)
            lock = json.loads((ROOT / 'sources.lock').read_text())
            with patch.object(install, 'build_deps', return_value=(base, base)) as deps, \
                 patch.object(install.wine, 'build', return_value=run) as build, \
                 patch.object(install, 'setup_steam') as steam:
                install.install(base, lock, args)
                steam.assert_not_called()
                args.build_only = False
                install.install(base, lock, args)
                steam.assert_called_once()
                deps.assert_called_once()
                build.assert_called_once()
                self.assertEqual(build.call_args.kwargs['archive_root'], ROOT / 'sources')
                self.assertTrue((base / 'current/build/wine').samefile(binary))

    def test_cs_public(self):
        with tempfile.TemporaryDirectory() as home:
            wine = Path(home) / '.cs-run-in-mac/current/build/wine'
            wine.parent.mkdir(parents=True)
            wine.write_text('#!/bin/sh\necho "$WINEPREFIX"\n')
            wine.chmod(0o700)
            result = subprocess.run(['sh', 'scripts/cs16.sh'], cwd=ROOT, text=True,
                                    capture_output=True, env=dict(os.environ, HOME=home))
            self.assertEqual(result.stdout.strip(), home + '/.cs-run-in-mac/prefix')

    def test_existing_shortcut_stops_before_download(self):
        from scripts import install
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, HOME=tmp):
            base = Path(tmp)
            shortcut = base / 'Desktop/Steam Wine.app'
            shortcut.parent.mkdir()
            shortcut.symlink_to('other')
            with patch('subprocess.run') as run, self.assertRaises(FileExistsError):
                install.setup_steam(base, base / 'wine', {'url': 'https://example.invalid/'})
            run.assert_not_called()
            self.assertTrue(shortcut.is_symlink())

    def test_external_prefix_is_untouched(self):
        from scripts import install
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, HOME=tmp):
            base = Path(tmp)
            (base / 'prefix').symlink_to(base)
            with patch('subprocess.run') as run, self.assertRaises(ValueError):
                install.setup_steam(base, base / 'wine', {})
            run.assert_not_called()

    def test_setup_order(self):
        import hashlib
        from scripts import install
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, HOME=tmp):
            base = Path(tmp)
            binary = base / 'wine'
            prefix = base / 'prefix'
            disk = prefix / 'drive_c'
            steam = disk / 'Program Files (x86)/Steam/steam.exe'
            actions = []

            def simulate(cmd, **kwargs):
                actions.append(cmd[1])
                if cmd[0] == '/usr/bin/curl':
                    Path(cmd[cmd.index('-o') + 1]).write_bytes(b'test')
                elif cmd[0] == 'osslsigncode':
                    return subprocess.CompletedProcess(cmd, 0, 'Subject: CN=Valve Corp.,O=Valve Corp.')
                elif cmd[1] == 'wineboot':
                    (disk / 'users').mkdir(parents=True)
                    drives = prefix / 'dosdevices'
                    drives.mkdir()
                    (drives / 'c:').symlink_to('../drive_c')
                    (drives / 'z:').symlink_to('/')
                elif cmd[1] == 'start':
                    self.assertFalse((prefix / 'dosdevices/z:').is_symlink())
                    self.assertIsNone(kwargs['env'].get('WINE_CS_FRAMES'))
                    self.assertEqual(kwargs['env']['WINEPREFIX'], str(prefix))
                    self.assertEqual(cmd[2], '/wait')
                    self.assertEqual((disk / cmd[3][3:].replace('\\', '/')).read_bytes(), b'test')
                    steam.parent.mkdir(parents=True)
                    steam.touch()
                else:
                    self.assertEqual(cmd[-2:], [str(binary), str(prefix)])

            with patch.dict(os.environ, WINE_CS_FRAMES='1'), patch('subprocess.run', side_effect=simulate):
                install.setup_steam(base, binary, dict(url='https://example.invalid/',
                                    signer='Valve Corp.', sha256=hashlib.sha256(b'test').hexdigest()))
            self.assertEqual(actions, ['-q', 'verify', 'wineboot', 'start',
                                       str(ROOT / 'scripts/install-steam-app.sh')])
            self.assertFalse(list(disk.rglob('SteamSetup.exe')))

    def test_unified_build_and_resume(self):
        from argparse import Namespace
        from scripts import install, release
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            args = Namespace(deps_only=False, build_only=True, unified=True)
            def stage(build, dest):
                (dest / 'bin').mkdir(parents=True)
                (dest / 'bin/wine').touch(mode=0o700)
            with patch.object(install, 'build_deps'), patch.object(install.wine, 'build') as build, \
                 patch.object(release, 'prepare_graphics') as tools, patch.object(release, 'build_graphics') as dxmt, \
                 patch.object(release, 'stage', side_effect=stage), patch.object(install, 'setup_steam') as steam:
                install.install(base, release.LOCK, args)
                steam.assert_not_called()
                args.build_only = False
                install.install(base, release.LOCK, args)
                tools.assert_called_once()
                dxmt.assert_called_once()
                build.assert_called_once()
                self.assertEqual(len(build.call_args.args[1]['patches']), len(release.unified_spec()['patches']))
                self.assertTrue(build.call_args.kwargs['portable'])
                self.assertTrue(steam.call_args.kwargs['unified'])
                self.assertEqual(steam.call_args.args[1].name, 'wine')
