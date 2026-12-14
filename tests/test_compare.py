import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/compare.py'


class CompareTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='wine runs ')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.first = self.root / 'one'
        self.second = self.root / 'two'
        for run in (self.first, self.second):
            build = run / 'build'
            (build / 'loader').mkdir(parents=True)
            (build / 'loader/wine').write_bytes(b'loader')
            (build / 'wine').symlink_to('loader/wine')
            (build / 'example.dll').write_bytes(b'MZ')
            (build / 'build.log').write_text(run.name)

    def compare(self):
        return subprocess.run([sys.executable, '-I', str(SCRIPT), str(self.first),
                               str(self.second)], capture_output=True, text=True)

    def test_equal(self):
        result = self.compare()
        self.assertEqual(result.returncode, 0, result.stderr)
        output = Path(result.stdout.splitlines()[0])
        self.assertEqual(output.parent, self.root)
        hashes = json.loads((output / 'first.json').read_text())
        self.assertEqual(hashes['loader/wine'], hashlib.sha256(b'loader').hexdigest())
        self.assertEqual(hashes['wine'], 'link:loader/wine')
        self.assertNotIn('build.log', hashes)

    def test_differences(self):
        build = self.second / 'build'
        (build / 'loader/wine').write_bytes(b'changed')
        (build / 'example.dll').rename(build / 'new.dll')
        result = self.compare()
        self.assertEqual(result.returncode, 1)
        output = Path(result.stdout.splitlines()[0])
        self.assertEqual((output / 'differences.txt').read_text().splitlines(),
                         ['- example.dll', '* loader/wine', '+ new.dll'])

    def test_missing_loader(self):
        (self.first / 'build/loader/wine').unlink()
        self.assertEqual(self.compare().returncode, 2)

    def test_same_directory(self):
        self.second = self.first
        self.assertEqual(self.compare().returncode, 2)

    def test_diagnose_without_changing_files(self):
        for index, run in enumerate((self.first, self.second)):
            image = bytearray(512)
            image[:2] = b'MZ'
            image[60] = 128
            image[128:132] = b'PE\0\0'
            image[136] = index
            image[148] = 224
            image[152:154] = b'\x0b\x01'
            image[216] = index
            image.extend(str(run).encode())
            (run / 'build/example.dll').write_bytes(image)
            (run / 'build/other.exe').write_bytes(image + bytes([index]))
        target = self.second / 'build/example.dll'
        before = target.read_bytes()
        result = self.compare()
        self.assertEqual(result.returncode, 1)
        self.assertIn('PE з різним часом COFF: 2', result.stdout)
        self.assertIn('PE зі шляхами обох збірок: 2', result.stdout)
        self.assertIn('PE з іншими відмінностями: 1', result.stdout)
        self.assertEqual(target.read_bytes(), before)
