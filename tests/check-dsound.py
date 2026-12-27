"""Порівняти роботу мікшера dsound.dll для i386 у двох збірках Wine. Тест не відтворює чутного звуку.

Кожен запуск записує рівно дві секунди виходу мікшера. Порядок запусків A B B A.
Потрібен пристрій виводу звуку з двома каналами. Перевірка триває близько хвилини.
"""
import argparse
from array import array
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from pcm import compare

# Частота, кількість каналів, гучність у сотих частках децибела. Звуки GoldSrc мають частоту 22050 Гц.
CASES = (('22050', '2', '0'), ('44100', '1', '-600'), ('48000', '2', '-300'))


def prepare(root, name, wine):
    folder = root / name
    folder.mkdir()
    env = dict(os.environ, WINEPREFIX=str(folder / 'prefix'), WINEDEBUG='-all', WINEDLLOVERRIDES='mscoree,mshtml=')
    subprocess.run([wine, 'cmd', '/c', 'exit'], env=env, cwd=folder, check=True, timeout=180, stderr=subprocess.DEVNULL)
    return folder, env


def run(program, wine, folder, env, case):
    output = subprocess.run([wine, program, *case], env=env, cwd=folder, check=True, timeout=60, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout
    rows = {words[0]: words for words in map(str.split, output.splitlines()) if words}
    row = rows['frames']
    return dict(zip(row[::2], map(float, row[1::2]))), int(rows['format'][1]), array('f', (folder / 'captured.f32').read_bytes())


def check(root, args):
    program = root / 'dsound-mix.exe'
    subprocess.run(['i686-w64-mingw32-gcc', '-O2', '-Wall', '-Werror', '-msse2', '-mfpmath=sse',
                    Path(__file__).with_name('dsound-mix.c'), '-ldsound', '-lole32', '-luuid', '-luser32',
                    '-o', program], check=True)
    builds = {'a': args.base, 'b': args.variant}
    with ThreadPoolExecutor(2) as pool:
        ready = dict(zip(builds, pool.map(lambda k: prepare(root, k, builds[k]), builds)))
    errors = []
    for case in CASES:
        print(f'{case[0]} Гц, каналів {case[1]}, гучність {int(case[2])/100:.0f} дБ')
        results = {name: run(program, builds[name[0]], *ready[name[0]], case) for name in ('a1', 'b1', 'b2', 'a2')}
        for a, b in (('a1', 'b1'), ('a2', 'b2')):
            (before, rate, x), (after, other, y) = results[a], results[b]
            if rate != other:
                raise ValueError('Частота пристрою змінилася під час перевірки')
            # Похибка в кроках 16-бітного звуку. compare відхиляє різну довжину, тишу, NaN і вихід за межі ±1.
            typical, largest = compare(x, y, rate)
            print(f"  {a} → {b}: процесорний час {before['cpu']:.2f} → {after['cpu']:.2f} с, найдовше очікування "
                  f"{before['worst']:.1f} → {after['worst']:.1f} мс, похибка 99,9 % до {typical:.2f}, найбільша {largest:.2f}", flush=True)
            if typical > .5 or largest > 2:
                errors.append(f'{case} {a} → {b}: звук змінився')
            # Звук із частотою пристрою Wine не перетворює, тому там виграш менший.
            if after['cpu'] > (.9 if int(case[0]) == rate else .5)*before['cpu']:
                errors.append(f'{case} {a} → {b}: процесорний час майже не зменшився')
    if errors:
        raise SystemExit('RED\n' + '\n'.join(errors))
    print('GREEN')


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
