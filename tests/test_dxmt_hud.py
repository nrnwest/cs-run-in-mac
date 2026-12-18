"""Перевірити обробку статистики D3D11 після застосування патчів."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from scripts.patches import apply_series


class DXMTHudTests(unittest.TestCase):
    def test_release_skips_hud_formatting_and_debug_keeps_it(self):
        root = Path(__file__).resolve().parents[1]
        spec = json.loads((root / 'sources.lock').read_text())['cs2']['dxmt']
        with tempfile.TemporaryDirectory() as folder:
            subprocess.run(['/usr/bin/tar', '-xf', root / spec['archive']], cwd=folder, check=True)
            tree = Path(folder) / 'dxmt'
            with tempfile.TemporaryFile(mode='w+') as log:
                apply_series(tree, root / 'patches/dxmt', spec['patches'], os.environ.copy(), log)
            code = (tree / 'src/d3d11/d3d11_swapchain.cpp').read_text()
        body = code.split('void UpdateStatistics(', 1)[1].split('{', 1)[1].split('\n  }', 1)[0]

        def preprocess(*flags):
            return subprocess.check_output(
                ['/usr/bin/clang', '-E', '-P', '-x', 'c++', *flags, '-'],
                input=body + '\n', text=True)

        debug = preprocess('-DDXMT_DEBUG=1')
        for token in ('hud.begin()', 'hud.printLine(std::format(', 'hud.end()'):
            self.assertIn(token, debug)
        self.assertFalse(preprocess().strip(), 'Реліз обчислює невидимі рядки HUD')
