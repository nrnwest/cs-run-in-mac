"""Перевірити, що літери вебсторінок CS 1.6 не обрізані. Порівнює Wine без патча 0034 і з ним.

Кожна програма працює в окремому тимчасовому prefix. Перевірка триває близько хвилини.
"""
import argparse
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import tempfile


def run(root, name, wine):
    env = dict(os.environ, WINEPREFIX=str(root / name), WINEDEBUG='-all', WINEDLLOVERRIDES='mscoree,mshtml=')
    result = subprocess.run([wine, root / 'glyph-sign.exe'], env=env, cwd=root, timeout=180,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    subprocess.run([wine.parent / 'wineserver', '-w'], env=env, check=True, timeout=60)
    return result.returncode, result.stdout.decode().replace('\r', '')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('base', type=Path)
    parser.add_argument('variant', type=Path)
    args = parser.parse_args()
    if not os.getuid() or not all(p.is_absolute() and p.is_file() for p in (args.base, args.variant)):
        parser.error('Потрібні два абсолютні шляхи до Wine і звичайний користувач')
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        root = Path(tmp)
        subprocess.run(['i686-w64-mingw32-gcc', '-O2', '-Wall', '-Werror', Path(__file__).with_name('glyph-sign.c'),
                        '-lgdi32', '-o', root / 'glyph-sign.exe'], check=True)
        with ThreadPoolExecutor(2) as pool:
            base, variant = pool.map(lambda item: run(root, *item), (('base', args.base), ('variant', args.variant)))
    print(f'База\n{base[1]}\nПатч 0034\n{variant[1]}')
    if base[0] != 1:
        raise SystemExit('RED — у базі немає помилки, порівнювати нічого')
    if variant[0]:
        raise SystemExit('RED — літери обрізані')
    print('GREEN — усі літери цілі')


if __name__ == '__main__':
    main()
