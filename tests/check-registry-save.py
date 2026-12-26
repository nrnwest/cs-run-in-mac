"""Порівняти затримку під час періодичного збереження реєстру та перевірити, що дані не втрачаються.

Кожна програма працює в окремому тимчасовому prefix. Перевірка триває близько півтори хвилини.
"""
import argparse
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time


def saved_tick(prefix):
    text = (prefix / 'system.reg').read_text(errors='replace')
    section = re.search(r'^\[Software\\\\(?:Wow6432Node\\\\)?CSRegistrySave\].*?(?=^\[|\Z)', text, re.M | re.S)
    tick = section and re.search(r'^"Tick"=dword:([0-9a-f]{8})$', section[0], re.M)
    return int(tick[1], 16) if tick else None


def environment(prefix):
    return dict(os.environ, WINEPREFIX=str(prefix), WINEDEBUG='-all', WINEDLLOVERRIDES='mscoree,mshtml=')


def prepare(prefix, wine):
    env = environment(prefix)
    subprocess.run([wine, 'cmd', '/c', 'exit'], env=env, check=True, timeout=180, stderr=subprocess.DEVNULL)
    subprocess.run([wine.parent / 'wineserver', '-w'], env=env, check=True, timeout=60)


def run(root, name, wine, seconds, template, locked=None, last=None):
    """locked — проміжок у секундах, коли запис у prefix заборонено. last — остання секунда зі зміною значення."""
    folder = root / name
    folder.mkdir()
    prefix = folder / 'prefix'
    subprocess.run(['/bin/cp', '-cRp', template, prefix], check=True)
    env = environment(prefix)
    registry = prefix / 'system.reg'
    stamp, saves, start = registry.stat().st_mtime_ns, [], time.monotonic()
    with (folder / 'times').open('w') as log:
        with subprocess.Popen([wine, root / 'registry-save.exe', str(seconds), str(last or seconds)], env=env, cwd=folder,
                              stdout=log, stderr=subprocess.DEVNULL) as process:
            try:
                while process.poll() is None:
                    t = time.monotonic() - start
                    if t > seconds + 60:
                        process.kill()
                        raise TimeoutError(name)
                    if locked:
                        prefix.chmod(0o500 if locked[0] < t < locked[1] else 0o700)
                    current = registry.stat().st_mtime_ns
                    if current != stamp:
                        stamp = current
                        saves.append((round(t, 2), saved_tick(prefix)))
                    time.sleep(.01)
            finally:
                prefix.chmod(0o700)
            if process.returncode:
                raise RuntimeError(f'{name} завершився з кодом {process.returncode}')
    subprocess.run([wine.parent / 'wineserver', '-w'], env=env, cwd=folder, check=True, timeout=60)
    rows = [line.split() for line in (folder / 'times').read_text().splitlines()]
    count, = [row for row in rows if row[0] == 'count']
    leftovers = [p.name for p in prefix.glob('reg*.tmp')]
    # Значення Tick у файлі показує секунду програми, коли відбулося збереження. Інші паузи Mac не враховуємо.
    slow = [(float(row[1]), float(row[2])) for row in rows if row[0] == 'slow']
    worst = max([ms for t, ms in slow for _, tick in saves if tick and tick - 1.3 < t < tick + .7], default=0)
    return {'name': name, 'count': int(count[1]), 'worst': worst, 'saves': saves,
            'final': saved_tick(prefix), 'leftovers': leftovers,
            'other': max([ms for _, ms in slow if ms != worst], default=0)}


def check(root, args):
    subprocess.run(['i686-w64-mingw32-gcc', '-O2', '-Wall', '-Werror', Path(__file__).with_name('registry-save.c'),
                    '-ladvapi32', '-o', root / 'registry-save.exe'], check=True)
    builds = {'a': args.base, 'b': args.variant}
    with ThreadPoolExecutor(5) as pool:
        list(pool.map(lambda k: prepare(root / k, builds[k]), builds))
        jobs = {}
        for name in ('a1', 'b1', 'b2', 'a2'):
            jobs[name] = pool.submit(run, root, name, builds[name[0]], 36, root / name[0])
            time.sleep(1.5)  # зсув, щоб збереження різних серверів не збігалися
        jobs['locked'] = pool.submit(run, root, 'locked', args.variant, 66, root / 'b', (25, 45), 20)
        results = {name: job.result() for name, job in jobs.items()}
    errors = []
    for name, r in results.items():
        print(f"{name}: запитів {r['count']}, пауза під час збереження {r['worst']:.1f} мс, найдовша інша {r['other']:.1f} мс, "
              f"збереження (с, Tick) {r['saves']}, після виходу {r['final']}", flush=True)
        last = 20 if name == 'locked' else 36
        if r['final'] != last:
            errors.append(f'{name}: втрачено останнє значення')
        if r['leftovers']:
            errors.append(f'{name}: залишилися тимчасові файли {r["leftovers"]}')
        if name != 'locked' and not any(tick and 25 < t < 36 for t, tick in r['saves']):
            errors.append(f'{name}: немає збереження на 30-й секунді')
    saves = results['locked']['saves']
    # Після 20-ї секунди реєстр не змінюється. Збереження на 30-й секунді заборонене. Тому запис на 60-й можливий лише
    # тоді, коли сервер запам’ятав невдалу спробу.
    if any(25 < t < 45 for t, _ in saves) or not any(tick == 20 and t > 45 for t, tick in saves):
        errors.append('locked: після невдалого запису дані не збережено наступного разу')
    for a, b in (('a1', 'b1'), ('a2', 'b2')):
        if results[a]['worst'] < 20:
            errors.append(f'{a}: у базі немає паузи, порівнювати нічого')
        if results[b]['worst'] > .5*results[a]['worst']:
            errors.append(f'{a} → {b}: затримка зменшилася менше ніж удвічі')
    if errors:
        raise SystemExit('RED\n' + '\n'.join(errors))
    print('GREEN — затримка щонайменше вдвічі менша, усі значення збережено')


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
