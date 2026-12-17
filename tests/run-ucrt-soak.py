"""Порівняти тривалий час обчислень і затримки синхронних запитів у тимчасових prefix."""
import argparse
import filecmp
import os
from pathlib import Path
import secrets
import statistics
import subprocess
import tempfile
import time


def run(root, name, wine, duration, read_only):
    folder = root / name
    folder.mkdir()
    prefix = folder / 'prefix'
    env = dict(os.environ, WINEPREFIX=str(prefix), WINEDEBUG='-all',
               WINEDLLOVERRIDES='mscoree,mshtml=')
    subprocess.run([wine, 'cmd', '/c', 'exit'], env=env, cwd=folder, check=True, timeout=90)
    subprocess.run([wine.parent / 'wineserver', '-w'], env=env, cwd=folder, check=True, timeout=60)
    if not filecmp.cmp(wine.parent.parent / 'lib/wine/i386-windows/ucrtbase.dll',
                        prefix / 'drive_c/windows/syswow64/ucrtbase.dll', shallow=False):
        raise ValueError('Не збігається UCRT')
    token = secrets.token_hex(16)
    (prefix / 'drive_c/isolated-probe.tmp').write_text(token)
    files = {f: f.stat().st_mtime_ns for f in prefix.glob('*.reg')}
    command = [wine, root / 'hl.exe', str(duration), token]
    if read_only:
        command.append('--no-key-changes')
    start = time.monotonic()
    with (folder / 'times').open('w') as log, (folder / 'writes').open('w') as writes:
        with subprocess.Popen(command, env=env,
                              cwd=folder, stdout=log) as process:
            while process.poll() is None:
                t = time.monotonic() - start
                if t > duration + 60:
                    process.kill()
                    raise TimeoutError(name)
                for f, stamp in files.items():
                    current = f.stat().st_mtime_ns
                    if current != stamp:
                        files[f] = current
                        print(round(t, 4), f.name, file=writes, flush=True)
                time.sleep(.005)
            if process.returncode:
                raise RuntimeError(f'{name} завершився з кодом {process.returncode}')


def report(folder):
    rows = [s.split() for s in (folder / 'times').read_text().splitlines()]
    samples = [r for r in rows if r[0] == 'math']
    if {r[1] for r in rows if r[0] == 'count'} != {'1', '2', '3'} or len(samples) < 2000:
        raise ValueError('Неповний журнал')
    values = sorted(float(r[3]) for r in samples if float(r[2]) > 5)
    result = statistics.median(values), values[int(.95*len(values))], values[int(.99*len(values))]
    print(folder.name, len(samples), result, 'паузи понад 15 мс',
          [sum(r[0] == 'slow' and r[1] == str(k) and float(r[3]) > 15 for r in rows)
           for k in (1, 2, 3)], flush=True)
    return result, [r[5] for r in samples]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('base', type=Path)
    parser.add_argument('variant', type=Path)
    parser.add_argument('--seconds', default=365, type=int, choices=range(30, 1801), metavar='N')
    parser.add_argument('--no-key-changes', action='store_true',
                        help='Не створювати ключі й не записувати значення у тестовій програмі')
    args = parser.parse_args()
    if not os.getuid() or not all(p.is_absolute() and p.is_file() for p in (args.base, args.variant)):
        parser.error('Потрібні два абсолютні шляхи до Wine і звичайний користувач')
    root = Path(tempfile.mkdtemp())
    print(root, flush=True)
    subprocess.run(['i686-w64-mingw32-gcc', '-O2', '-Wall', '-Werror', '-msse2', '-mfpmath=sse',
                    Path(__file__).with_name('ucrt-soak.c'), '-ladvapi32', '-luser32',
                    '-o', root / 'hl.exe'], check=True)
    results = {}
    for key in ('a1', 'b1', 'b2', 'a2'):
        run(root, key, args.base if key.startswith('a') else args.variant, args.seconds,
            args.no_key_changes)
        results[key] = report(root / key)
    for pair in ('1', '2'):
        (a, x), (b, y) = results['a'+pair], results['b'+pair]
        size = min(len(x), len(y))
        if x[:size] != y[:size]:
            raise ValueError('Змінилися результати обчислень')
        if any(b[i] > .8*a[i] for i in range(2)):
            raise SystemExit('RED — виграш менше 20% для медіани або p95')
    print('GREEN — перевірено результати, медіану та p95')


if __name__ == '__main__':
    main()
