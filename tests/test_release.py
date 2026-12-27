import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import wine

ROOT = Path(__file__).resolve().parents[1]


class ReleaseTests(unittest.TestCase):
    def test_gl_build(self):
        from scripts.patches import verified_series
        spec = json.loads((ROOT / 'sources.lock').read_text())['wine']
        patches = verified_series(ROOT / 'patches/wine', spec['patches'])
        self.assertEqual([name[:4] for name, _ in patches], ['0001', '0002', '0003', '0004', '0005', '0006', '0007', '0008', '0009', '0010', '0011', '0012', '0013', '0014', '0015', '0016', '0017', '0018', '0019', '0020', '0021'])
        with tempfile.TemporaryDirectory() as tmp:
            makefile = Path(tmp) / 'Makefile'
            makefile.write_text('i386_CFLAGS = -g -O2\n')
            wine.configure_sse(makefile, spec)
            sound = ' '.join(f'dlls/dsound/i386-windows/{name}.o' for name in
                             ('buffer', 'dsound', 'dsound_convert', 'mixer', 'primary', 'sound3d'))
            self.assertEqual([line for line in makefile.read_text().splitlines()[1:] if line], [
                             'dlls/opengl32/i386-windows/thunks.o dlls/opengl32/i386-windows/wgl.o: '
                             'i386_CFLAGS += -msse2 -mfpmath=sse',
                             sound + ': i386_CFLAGS += -msse2 -mfpmath=sse'])

    def test_sse_libraries(self):
        spec = json.loads((ROOT / 'sources.lock').read_text())['wine']
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            paths = [work / f'dlls/{name}/i386-windows/{name}.dll' for name in ('opengl32', 'dsound')]
            for path in paths:
                path.parent.mkdir(parents=True)
                path.write_bytes(b'MZ')
            wine.check_sse_libraries(work, spec)
            paths[1].write_bytes(b'')
            with self.assertRaisesRegex(FileNotFoundError, 'dsound'):
                wine.check_sse_libraries(work, spec)
            paths[1].unlink()
            with self.assertRaisesRegex(FileNotFoundError, 'dsound'):
                wine.check_sse_libraries(work, spec)

    def test_portable(self):
        spec = json.loads((ROOT / 'sources.lock').read_text())['wine']
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            for name in ['lib/libgnutls.30.dylib', 'lib/libfreetype.6.dylib',
                         'include/gnutls/gnutls.h', 'include/freetype2/ft2build.h']:
                path = work / name
                path.parent.mkdir(exist_ok=True, parents=True)
                path.touch()
            with patch.object(wine, 'verify', return_value=work / 'archive'), \
                 patch('subprocess.Popen', side_effect=InterruptedError) as proc:
                with self.assertRaises(InterruptedError):
                    wine.build(work, spec, freetype=work, gnutls=work, portable=True)
            env = proc.call_args.kwargs['env']
            for name, lib in [('gnutls', 'libgnutls.30.dylib'), ('freetype', 'libfreetype.6.dylib')]:
                self.assertEqual(env['ac_cv_lib_soname_' + name], '@loader_path/' + lib)

    def test_external_links(self):
        from scripts import release
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'external').symlink_to('/Users')
            with self.assertRaises(ValueError):
                release.check_tree(root)

    def test_private_data(self):
        from scripts import release
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'loginusers.vdf').touch()
            with self.assertRaises(ValueError):
                release.check_tree(root)

    def test_verifier_sources(self):
        import subprocess
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'openssl-4.1.0.tar.gz').write_bytes(b'wrong')
            result = subprocess.run(['sh', 'scripts/build-verifier.sh', tmp], cwd=ROOT,
                                    capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('FAILED', result.stdout + result.stderr)
            self.assertFalse((Path(tmp) / 'openssl-4.1.0').exists())

    def test_dependency_rewrite(self):
        from scripts import release
        self.assertEqual(release.link_target('/old path/lib/libgmp.10.dylib', {'libgmp.10.dylib'}),
                         '@loader_path/libgmp.10.dylib')
        for name in ['/usr/lib/libz.1.dylib', '/System/Library/Frameworks/Foundation.framework/Versions/C/Foundation']:
            self.assertEqual(release.link_target(name, set()), name)
        with self.assertRaises(ValueError):
            release.link_target('/opt/homebrew/unknown.dylib', set())

    def test_manifest(self):
        from scripts import release
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'file').write_bytes(b'abc')
            (root / 'alias').symlink_to('file')
            release.check_tree(root)
            values = release.hashes(root)
            self.assertEqual(values['alias'], values['file'])
            self.assertEqual(values['file'], 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad')

    def test_sbom_and_checksums(self):
        from scripts import release
        names = {item['name'] for item in release.sbom()['components']}
        self.assertEqual(names, {'Wine', 'FreeType', 'gmp', 'nettle', 'libtasn1', 'gnutls',
                                 'osslsigncode', 'openssl', 'dxmt', 'llvm-project', 'meson', 'ninja', 'directx'})
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'sample.dmg').write_bytes(b'abc')
            release.checksums(root)
            self.assertEqual((root / 'SHA256SUMS').read_text(),
                             'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad  sample.dmg\n')

    def test_local_paths(self):
        from scripts import release
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'sample.so').write_bytes(b'fake' + b'/private/' + b'tmp/example/lib')
            with self.assertRaises(ValueError):
                release.check_tree(root)

    def test_verify_bundle(self):
        from scripts import release
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'file').write_bytes(b'abc')
            manifest = {'files': release.hashes(root)}
            release.verify_files(root, manifest)
            (root / 'file').write_bytes(b'abd')
            with self.assertRaises(ValueError):
                release.verify_files(root, manifest)
            (root / 'file').write_bytes(b'abc')
            (root / 'extra').touch()
            with self.assertRaises(ValueError):
                release.verify_files(root, manifest)

    def test_locked_verifier(self):
        lock = json.loads((ROOT / 'sources.lock').read_text())
        script = (ROOT / 'scripts/build-verifier.sh').read_text()
        self.assertEqual(len(lock['release_verifier']), 2)
        for spec in lock['release_verifier']:
            self.assertIn(' '.join([spec['archive'], spec['url'], spec['sha256']]), script)

    def test_direct_steam(self):
        app = (ROOT / 'launcher/Sources/CSMac/App.swift').read_text()
        self.assertNotIn('Button(', app)
        self.assertIn('orderOut', app)
        self.assertIn('WineAppWillActivateNotification', app)
        from scripts import release
        self.assertEqual(release.VERSION, '1.1.6')
        self.assertIn('steam-bridge.exe', (ROOT / 'scripts/release.py').read_text())

    def test_source_archive_includes_research_tools(self):
        script = (ROOT / 'scripts/release.py').read_text()
        import ast
        calls = (node for node in ast.walk(ast.parse(script)) if isinstance(node, ast.Call))
        commands = [[arg.value for arg in call.args if isinstance(arg, ast.Constant)] for call in calls]
        archive, = [args for args in commands if args[:3] == ['git', '-C', 'archive']]
        self.assertIn('.agents/skills/cs2-mac-research', archive)
        for file in ('Makefile', 'README.md', 'README.uk.md', 'licenses', 'sources', 'verification'):
            self.assertIn(file, archive)

    def test_bundle_version(self):
        import plistlib
        from scripts import release
        with tempfile.TemporaryDirectory() as work:
            out = Path(work)
            with patch.object(release, 'run', side_effect=RuntimeError('swiftc')):
                with self.assertRaisesRegex(RuntimeError, 'swiftc'):
                    release.bundle(None, None, out)
            info = plistlib.loads((out / 'image/CS Mac.app/Contents/Info.plist').read_bytes())
            self.assertEqual(info['CFBundleVersion'], '16')
            self.assertEqual(info['CFBundleShortVersionString'], release.VERSION)

    def test_dock_lifecycle(self):
        app = (ROOT / 'launcher/Sources/CSMac/App.swift').read_text()
        self.assertIn('setActivationPolicy(.regular)', app)
        self.assertIn('applicationShouldHandleReopen', app)
        self.assertIn('applicationShouldTerminate', app)
        self.assertIn('reply(toApplicationShouldTerminate:', app)
        self.assertIn('keyEquivalent: "q"', app)

class UnifiedBuildTests(unittest.TestCase):
    def test_isolated_wine_build(self):
        from scripts import release, patches
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp) / 'series'
            spec = release.unified_wine(directory)
            self.assertEqual(len(release.LOCK['wine']['patches']), 21)
            self.assertEqual(len(patches.verified_series(directory, spec['patches'])), 29)
            self.assertEqual(spec['patches'][21]['file'], '0022-metal-view.patch')
            self.assertEqual(spec['patches'][24]['file'], '0025-sqrt-zero.patch')
            self.assertEqual(spec['patches'][25]['file'], '0026-steam-dock.patch')

    def test_graphics_inputs(self):
        from scripts import release
        sources = release.graphics_sources()
        self.assertEqual(set(sources), {'dxmt', 'llvm-project', 'ninja', 'meson', 'directx'})
        with patch.dict(release.LOCK['cs2']['dxmt'], sha256='0' * 64):
            with self.assertRaises(ValueError):
                release.graphics_sources()

    def test_graphics_install(self):
        from scripts import release
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            stage = work / 'stage'
            dest = work / 'runtime/lib/wine'
            for folder in ['x86_64-windows', 'x86_64-unix']:
                (stage / folder).mkdir(parents=True)
                (dest / folder).mkdir(parents=True)
            for dll in ['winemetal', 'd3d10core', 'dxgi', 'd3d11']:
                (stage / 'x86_64-windows' / (dll + '.dll')).write_bytes(bytes(64) + b'Wine builtin DLL')
            (stage / 'x86_64-unix/winemetal.so').write_bytes(b'test')
            with patch.object(release, 'run'):
                release.stage_graphics(stage, work / 'runtime')
                self.assertEqual((dest / 'x86_64-unix/winemetal.so').read_bytes(), b'test')
                self.assertFalse((dest / 'i386-windows').exists())
                (stage / 'x86_64-windows/dxgi.dll').write_bytes(b'wrong')
                with self.assertRaises(ValueError):
                    release.stage_graphics(stage, work / 'runtime')

    def test_graphics_preparation(self):
        from scripts import release
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.object(release, 'graphics_sources', side_effect=ValueError('bad source')):
                with self.assertRaisesRegex(ValueError, 'bad source'):
                    release.prepare_graphics(root)
                self.assertFalse((root / 'graphics').exists())

    def test_graphics_manifest(self):
        from scripts import release
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            stage = work / 'stage'
            stage.mkdir()
            (stage / 'driver').write_bytes(b'changed')
            release.write(work / 'graphics.json', {'sources': release.LOCK['cs2'], 'files': {}})
            with self.assertRaises(ValueError):
                release.verify_graphics(work)

    def test_graphics_version_from_lock(self):
        from scripts import release
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            template = work / 'graphics/dxmt/version.h.in'
            template.parent.mkdir(parents=True)
            template.write_text('#define DXMT_VERSION "@VCS_TAG@"\n')
            with patch.object(release, 'run', side_effect=RuntimeError('meson')):
                with self.assertRaisesRegex(RuntimeError, 'meson'):
                    release.build_graphics(work, work / 'wine')
            self.assertEqual(template.read_text(), '#define DXMT_VERSION "v0.81"\n')
