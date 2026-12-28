import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / 'patches/wine/cs2/0031-opengl32-even-frames.patch'


class EvenFrames(unittest.TestCase):
    def test_timing(self):
        """Правила показу кадрів із патча 0031 на штучних іграх, без Wine та екрана."""
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(['git', 'apply', '--include=dlls/opengl32/cs_even.h', PATCH], cwd=tmp, check=True)
            program = Path(tmp) / 'even-frames'
            subprocess.run(['clang', '-std=c11', '-Wall', '-Wextra', '-Werror', '-O2', '-fsanitize=undefined',
                            '-fno-sanitize-recover=undefined', '-I', Path(tmp) / 'dlls/opengl32',
                            ROOT / 'tests/even-frames.c', '-o', program], check=True)
            result = subprocess.run([program], capture_output=True, text=True)
            self.assertEqual((result.returncode, result.stdout), (0, 'OK\n'))
