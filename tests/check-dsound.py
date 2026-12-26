"""Порівняти роботу мікшера dsound.dll для i386 у двох збірках Wine. Тест не відтворює чутного звуку.

Потрібен пристрій виводу звуку. Перевірка триває близько хвилини.
"""
import argparse
from array import array
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


def prepare(root, name, wine):
    folder = root / name
    folder.mkdir()
    env = dict(os.environ, WINEPREFIX=str(folder / 'prefix'), WINEDEBUG='-all', WINEDLLOVERRIDES='mscoree,mshtml=')
    subprocess.run([wine, 'cmd', '/c', 'exit'], env=env, cwd=folder, check=True, timeout=180, stderr=subprocess.DEVNULL)
    return folder, env


def run(program, wine, folder, env):
    output = subprocess.run([wine, program], env=env, cwd=folder, check=True, timeout=60, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout
    row, = [line.split() for line in output.splitlines() if line.startswith('frames ')]
    result = dict(zip(row[::2], map(float, row[1::2])))
    samples = array('f', (folder / 'captured.f32').read_bytes())
    start = next(i for i, x in enumerate(samples) if x)
    return result, samples[start - start % 2:]


def check(root, args):
    program = root / 'dsound-mix.exe'
    subprocess.run(['i686-w64-mingw32-gcc', '-O2', '-Wall', '-Werror', '-msse2', '-mfpmath=sse',
                    Path(__file__).with_name('dsound-mix.c'), '-ldsound', '-lole32', '-luuid', '-luser32',
                    '-o', program], check=True)
    builds = {'a': args.base, 'b': args.variant}
    with ThreadPoolExecutor(2) as pool:
        ready = dict(zip(builds, pool.map(lambda k: prepare(root, k, builds[k]), builds)))
    results, errors = {}, []
    for name in ('a1', 'b1', 'b2', 'a2'):
        results[name] = run(program, builds[name[0]], *ready[name[0]])
        r = results[name][0]
        print(f"{name}: кадрів {r['frames']:.0f}, очікувань понад 5 мс {r['slow']:.0f}, найдовше {r['worst']:.1f} мс, "
              f"процесорний час {r['cpu']:.2f} с за 6 с", flush=True)
    for a, b in (('a1', 'b1'), ('a2', 'b2')):
        (before, x), (after, y) = results[a], results[b]
        size = min(len(x), len(y))
        # Дві секунди стереозвуку з частотою від 44100 Гц. Крок 16-бітного звуку дорівнює 1/32768.
        if size < 4*44100:
            raise ValueError('Замало даних для порівняння звуку')
        # Число float має 24 біти. За 30 мс домішування це зсуває позицію фільтра не більше ніж на 0,008 кроку,
        # тобто приблизно на один крок 16-бітного звуку для гучного тону 9 кГц. 64-бітна dsound.dll округлює так само.
        difference = sorted(abs(p - q)*32768 for p, q in zip(x[:size], y[:size]))
        typical, largest = difference[int(.999*len(difference))], difference[-1]
        print(f'{a} → {b}: відмінність звуку в кроках 16-бітного звуку: 99,9 % до {typical:.2f}, найбільша {largest:.2f}, кадрів {size//2}')
        if typical > .5 or largest > 2:
            errors.append(f'{a} → {b}: звук змінився')
        if after['cpu'] > .5*before['cpu']:
            errors.append(f'{a} → {b}: процесорний час зменшився менше ніж удвічі')
        if after['slow'] > .5*before['slow']:
            errors.append(f'{a} → {b}: довгих очікувань стало менше ніж удвічі')
    if errors:
        raise SystemExit('RED\n' + '\n'.join(errors))
    print('GREEN — звук збігається, мікшер працює щонайменше вдвічі швидше')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('base', type=Path)
    parser.add_argument('variant', type=Path)
    parser.add_argument('--keep', action='store_true', help='Не видаляти тимчасовий каталог')
    args = parser.parse_args()
    if not os.getuid() or not all(p.is_absolute() and p.is_file() for p in (args.base, args.variant)):
        parser.error('Потрібні два абсолютні шляхи до Wine і звичайний користувач')
    root = Path(tempfile.mkdtemp())
    try:
        check(root, args)
    finally:
        # Кілька prefix займають до 3 ГБ, тому каталог видаляється завжди, крім запуску з --keep.
        if args.keep:
            print(root)
        else:
            shutil.rmtree(root, ignore_errors=True)


if __name__ == '__main__':
    main()
