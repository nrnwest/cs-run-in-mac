import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts import release


class Wine116(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        root = Path(tmp.name)
        spec = release.unified_wine(root / 'series')
        cls.src = root / 'wine-11.0'
        names = ['dlls/win32u/freetype.c', 'programs/wineboot/wineboot.c']
        subprocess.run(['tar', 'xf', release.ROOT / spec['archive'],
                        *['wine-11.0/' + f for f in names]], cwd=root, check=True)
        for entry in spec['patches']:
            subprocess.run(['git', 'apply', *['--include=' + f for f in names],
                            root / 'series' / entry['file']], cwd=cls.src, check=True)

    def test_name(self):
        source = (self.src / 'programs/wineboot/wineboot.c').read_text()
        self.assertIn('res->ai_canonname && strcasecmp( res->ai_canonname, "localhost" )', source)

    def test_fixed(self):
        text = (self.src / 'dlls/win32u/freetype.c').read_text()
        body = text.split('FT_FixedFromFIXED(FIXED f)', 1)[1].split('}', 1)[0]
        code = '''
#include <stdint.h>
typedef struct {int16_t value; uint16_t fract;} FIXED;
static FT_Fixed convert(FIXED f) ''' + body + '''}
int main(void) {
    unsigned fractions[] = {0, 1, 32767, 32768, 65535};
    for (int i = -32768; i <= 32767; ++i)
        for (int j = 0; j < 5; ++j)
            if (convert((FIXED){i, fractions[j]}) != i * 65536LL + fractions[j]) return 1;
    return 0;
}
'''
        for width in ('int32_t', 'int64_t'):
            with self.subTest(width=width):
                exe = self.src / width
                subprocess.run(['clang', '-std=c11', '-O2', '-fsanitize=shift', '-fno-sanitize-recover=shift',
                                '-DFT_Fixed=' + width, '-x', 'c', '-', '-o', exe], input=code, text=True, check=True)
                subprocess.run([exe], check=True)
