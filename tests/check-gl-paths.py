"""Перевірити інваріанти у пропатченому дереві Wine."""
import subprocess
import sys
from pathlib import Path

root = Path(sys.argv[1]) / 'dlls/opengl32'
unix = (root / 'unix_wgl.c').read_text()
group = unix.split('static UINT cs_draw_group(', 1)[1].split('static NTSTATUS cs_draw(', 1)[0]
assert 'cs_three_groups(' in group.split('indices[used++]', 1)[0], 'Індекси обчислюються до перевірки трьох груп'
source = """
typedef unsigned int UINT;
typedef unsigned long long UINT64;
typedef int BOOL;
#include "cs_batch.h"
_Static_assert(sizeof(struct cs_command) == 20, "command size");
_Static_assert(sizeof(struct cs_batch) < 83000, "batch size");
"""
subprocess.run(['cc', '-I', str(root), '-x', 'c', '-fsyntax-only', '-'], input=source, text=True, check=True)
fast = (root / 'private.h').read_text()
assert 'CS_VERTEX_RGB' in fast and 'case CS_VERTEX_RGB:' in unix, 'Немає пакування вершини й резервного відтворення'
assert 'struct cs_vertex vertices[' not in group, 'Пакет повторно копіює масив вершин'
