import os
from pathlib import Path
import tempfile
import unittest
import subprocess
from scripts import release


class UnifiedWine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        root = Path(temp.name)
        spec = release.unified_wine(root / 'series')
        cls.src = root / 'wine-11.0/dlls'
        names = ['opengl32/wgl.c', 'opengl32/unix_wgl.c', 'msvcrt/math.c']
        subprocess.run(['tar', 'xf', release.ROOT / spec['archive'],
                        *['wine-11.0/dlls/' + f for f in names]], cwd=root, check=True)
        for entry in spec['patches']:
            subprocess.run(['git', 'apply', *['--include=dlls/' + f for f in names],
                            root / 'series' / entry['file']], cwd=cls.src.parent, check=True)

    def test_zero(self):
        body = (self.src / 'msvcrt/math.c').read_text().split('void __cdecl __libm_sse2_sqrt_precise(void)')[1]
        self.assertIn('0x7fffffffffffffffULL', body.split('stmxcsr')[0])

    def test_telemetry(self):
        src = (self.src / 'opengl32/wgl.c').read_text()
        self.assertIn('batch_flush_us,previous_write_us', src.split('static void cs_write_frame')[0].split('static struct cs_metrics *cs_start_metrics')[-1][:500])
        self.assertIn('end - start - m->batch_flush', src)

    def test_state(self):
        src = (self.src / 'opengl32/unix_wgl.c').read_text().split('NTSTATUS cs_draw(')[1]
        self.assertIn('cmd[2].code == code', src[:2400])
        self.assertIn('i + 2 < count', src[:2400])

    def test_interleaved_states(self):
        src = (self.src / 'opengl32/unix_wgl.c').read_text().split('NTSTATUS cs_draw(')[1]
        cases = src[src.index('case unix_glDepthMask:'):src.index('case CS_VERTEX_RGB:')]
        harness = r"""
#include <assert.h>
#include <string.h>
typedef unsigned UINT;
typedef unsigned char GLboolean;
enum { unix_glDepthMask = 7, unix_glBlendFunc, GL_ONE = 1, GL_ZERO = 0,
       GL_SRC_ALPHA = 32, GL_ONE_MINUS_SRC_ALPHA = 33 };
struct cs_command { UINT code; UINT data[2]; };
struct metrics { UINT timing, state_skips; };
/* With joining on, cs_repeated leaves these out instead. tests/test-gl-state.sh checks that with pictures. */
static int cs_joining(void) { return 0; }
unsigned run(struct cs_command *commands, UINT count) {
    struct metrics metrics = {1, 0}, *batch = &metrics;
    for (UINT i=0; i<count; ++i) {
        struct cs_command *cmd = commands + i;
        UINT code = cmd->code;
        switch (code) {
""" + cases + r"""
        }
    }
    return metrics.state_skips;
}
int main(void) {
    struct cs_command a = {7,{1,0}}, b = {8,{1,0}}, x = {9,{0,0}};
    struct cs_command seq[] = {a,b,a,b};
    assert(run(seq,1) == 0 && run(seq,2) == 0);
    assert(run(seq,3) == 1 && run(seq,4) == 2);
    seq[1] = x;
    assert(run(seq,4) == 0);
    seq[1] = b;
    seq[1].data[0] = 100;
    assert(run(seq,4) == 0);
    seq[1] = b;
    seq[2].data[0] = 0;
    assert(run(seq,3) == 0);
    return 0;
}
"""
        root = self.src.parent
        (root / 'state.c').write_text(harness)
        subprocess.run(['cc', '-std=c11', 'state.c', '-o', 'state'], cwd=root, check=True)
        subprocess.run([root / 'state'], cwd=root, check=True, timeout=5)
