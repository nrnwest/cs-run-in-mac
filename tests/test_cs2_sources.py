"""Перевірити відокремлення графічних патчів CS2."""
import json
import unittest
from pathlib import Path

from scripts.patches import verified_series


class CS2Sources(unittest.TestCase):
    def test_isolated_series(self):
        root = Path(__file__).resolve().parents[1]
        lock = json.loads((root / 'sources.lock').read_text())
        self.assertIn('cs2', lock)
        base = lock['wine']['patches']
        self.assertEqual(lock['cs2']['wine']['base'], base[-1]['commit'])
        for key, path in [('wine', 'wine/cs2'), ('dxmt', 'dxmt')]:
            changes = lock['cs2'][key]['patches']
            self.assertTrue({p['commit'] for p in base}.isdisjoint(p['commit'] for p in changes))
            for name, data in verified_series(root / 'patches' / path, changes):
                entry = next(p for p in changes if p['file'] == name)
                self.assertTrue(data.startswith(f"From {entry['commit']} ".encode()))

    def test_shader_source_uses_stdin(self):
        import subprocess
        import tempfile
        wrapper = Path(__file__).resolve().parents[1] / 'scripts/cs2/tools/xcrun'
        self.assertTrue(wrapper.is_file())
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'air_msad.metal'
            source.write_text('kernel void test() {}')
            probe = Path(folder) / 'probe'
            probe.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\ncat\n')
            probe.chmod(0o700)
            result = subprocess.run([wrapper, '-sdk', 'macosx', 'metal', '-o', 'out.air',
                                     '-c', source, '-std=metal3.1'], check=True, text=True,
                                    input='', capture_output=True, env={'CS_MAC_XCRUN': str(probe)})
            self.assertEqual(result.stdout.splitlines(), [
                '-sdk', 'macosx', 'metal', '-o', 'out.air', '-c', '-x', 'metal', '-',
                '-std=metal3.1', 'kernel void test() {}'])

    def test_cross_build_target(self):
        import configparser
        config = configparser.ConfigParser(interpolation=None)
        config.read(Path(__file__).resolve().parents[1] / 'scripts/cs2/win64.ini')
        self.assertIn('x86_64-w64-windows-gnu', config['binaries']['cpp'])
        self.assertEqual(config['host_machine']['system'], "'windows'")
        self.assertEqual(config['host_machine']['cpu_family'], "'x86_64'")

    def test_mounted_metal(self):
        import subprocess
        import tempfile
        wrapper = Path(__file__).resolve().parents[1] / 'scripts/cs2/tools/xcrun'
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for tool in ('metal', 'metallib'):
                probe = root / tool
                probe.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\ncat\n')
                probe.chmod(0o700)
                source = root / 'air_msad.metal'
                source.write_text('shader')
                args = ['-o', 'out', '-c', str(source)] if tool == 'metal' else ['-o', 'out', 'a.air']
                result = subprocess.run([wrapper, '-sdk', 'macosx', tool, *args], cwd=root,
                                        input='', text=True, capture_output=True,
                                        env={'CS_MAC_METAL_BIN': tmp, 'CS_MAC_XCRUN': '/usr/bin/false'})
                self.assertEqual(result.returncode, 0)
                self.assertEqual(result.stdout.splitlines(), ['-o', 'out', '-c', '-x', 'metal', '-', 'shader']
                                 if tool == 'metal' else args)
