import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from scripts import release


class DXMT(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        subprocess.run(['tar', 'xf', release.graphics_sources()['dxmt']], cwd=cls.root, check=True)
        cls.src = cls.root / 'dxmt/src'
        with (cls.root / 'patch.log').open('w') as log:
            release.install.patches.apply_series(cls.src.parent, release.ROOT / 'patches/dxmt',
                release.LOCK['cs2']['dxmt']['patches'], os.environ.copy(), log)

    def test_lifetime(self):
        cache = (self.src / 'd3d11/d3d11_pipeline_cache.cpp').read_text()
        self.assertGreater(cache.index('scheduler_;'), cache.index('mutex_cs_;'))
        tasks = (self.src / 'dxmt/dxmt_tasks.hpp').read_text()
        stop = tasks.split('::~task_scheduler() {')[1].split('worker_cond_.notify_all()')[0]
        self.assertRegex(stop, r'lock\(worker_mutex_\);\s*destroyed.store\(true\);\s*\}')

    def test_workers(self):
        root = self.root
        (root / 'thread.hpp').write_text("""
#include <thread>
#include <mutex>
#include <condition_variable>
#include <cstdint>
#include <atomic>
namespace dxmt {
using std::thread;
using std::mutex;
inline std::atomic<int> broadcasts{0};
struct condition_variable : std::condition_variable {
  void notify_all() { ++broadcasts; std::condition_variable::notify_all(); }
};
}
""")
        (root / 'util_win32_compat.h').write_text('#define SetThreadPriority(...) ((void)0)\n')
        (root / 'test.cpp').write_text("""
#include "dxmt_tasks.hpp"
#include <cassert>
namespace dxmt {
std::atomic<int> done{0};
template<> int task_trait<int>::run_task(int t) { return t == 2 && !done ? 1 : t; }
template<> bool task_trait<int>::get_done(int) { return done != 0; }
template<> void task_trait<int>::set_done(int) { ++done; }
}
int main() {
  using namespace dxmt;
  for (int i = 0; i < 50; ++i) {
    done = 0;
    task_scheduler<int> s;
    s.submit(2);
    s.submit(1);
    while (done != 2) std::this_thread::yield();
  }
  int before = broadcasts;
  {
    done = 0;
    task_scheduler<int> s;
    for (int i = 0; i < 200; ++i) s.submit(1);
    while (done != 200) std::this_thread::yield();
  }
  return broadcasts - before == 1 ? 0 : 1;
}
""")
        subprocess.run(['c++', '-std=c++17', '-pthread', '-I', root, '-I', self.src / 'dxmt',
                        'test.cpp', '-o', 'test'], cwd=root, check=True)
        self.assertEqual(subprocess.run([root / 'test'], timeout=12).returncode, 0)

    def test_texture(self):
        src = (self.src / 'dxmt/dxmt_texture.cpp').read_text()
        body = src.split('Texture::prepareAllocationViews(', 1)[1].split('\n}', 1)[0]
        self.assertNotIn('version < version_', body)
        self.assertLess(body.index('lock.unlock()'), body.index('new TextureView(allocation,'))
        lookup = src.split('TextureViewKey Texture::checkViewUseFormat(', 1)[1].split('\n}', 1)[0]
        self.assertIn('last_format_', lookup)
        self.assertIn('last_index_', lookup)
        self.assertLess(lookup.index('return last_key_'), lookup.index('createView('))

    def test_texture_behavior(self):
        src = (self.src / 'dxmt/dxmt_texture.cpp').read_text()
        header = (self.src / 'dxmt/dxmt_texture.hpp').read_text()
        program = """
#include <atomic>
#include <cassert>
#include <memory>
#include <mutex>
#include <shared_mutex>
#include <vector>
#include <cstdint>
namespace dxmt {
using std::shared_mutex;
using WMTPixelFormat = unsigned;
using WMTTextureType = unsigned;
#define unlikely(x) (x)
""" + header[header.index('struct TextureViewDescriptor {'):header.index('  operator uint64_t()')] + """
};
struct TextureAllocation;
int created = 0;
struct TextureView {
  unsigned key = 0;
  TextureView(TextureAllocation *) { ++created; }
  TextureView(TextureAllocation *, unsigned index, TextureViewDescriptor) : key(index) { ++created; }
};
using TextureViewRef = std::shared_ptr<TextureView>;
struct TextureAllocation { std::vector<TextureViewRef> cached_view_; };
struct Texture {
  struct { unsigned mipmap_level_count = 1; } info_;
  dxmt::shared_mutex mutex_;
  std::vector<TextureViewDescriptor> viewDescriptors_;
  unsigned version_ = 0;
""" + header[header.index('  void prepareAllocationViews'):header.index('  WMTTextureInfo info_;', header.index('  void prepareAllocationViews'))] + """
  TextureViewKey createView(TextureViewDescriptor const &);
  TextureViewKey checkViewUseFormat(TextureViewKey, WMTPixelFormat);
  TextureView &view(TextureViewKey, TextureAllocation *);
};
"""
        for signature in ('void\nTexture::prepareAllocationViews', 'TextureViewKey\nTexture::createView',
                          'TextureView &\nTexture::view(TextureViewKey key, TextureAllocation*',
                          'TextureViewKey Texture::checkViewUseFormat'):
            pos = src.index(signature)
            program += src[pos:src.index('\n}', pos) + 2] + '\n'
        program += """
}
int main() {
  using namespace dxmt;
  Texture t;
  TextureViewDescriptor d{};
  d.format = 1;
  auto full = t.createView(d);
  auto a = t.checkViewUseFormat(full, 2);
  auto b = t.checkViewUseFormat(full, 3);
  assert(t.checkViewUseFormat(full, 3).index == b.index);
  assert(t.checkViewUseFormat(full, 2).index == a.index);
  assert(t.checkViewUseFormat(full, 1).index == 0 && t.version_ == 3);
  TextureAllocation alloc, other;
  assert(t.view(full, &alloc).key == 0 && created == 1);
  auto *ptr = &t.view(b, &alloc);
  assert(ptr->key == 2 && created == 2);
  assert(t.view(a, &alloc).key == 1 && created == 3);
  assert(&t.view(b, &alloc) == ptr && created == 3);
  assert(t.view(b, &other).key == 2 && created == 4);
  assert(t.view(full, &other).key == 0 && created == 5);
}
"""
        (self.root / 'texture.cpp').write_text(program)
        subprocess.run(['c++', '-std=c++20', 'texture.cpp', '-o', 'texture'], cwd=self.root, check=True)
        subprocess.run([self.root / 'texture'], cwd=self.root, check=True, timeout=10)
