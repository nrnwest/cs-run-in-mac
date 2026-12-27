"""Перевірити збереження реєстру в дочірньому процесі. Порівнює Wine без патча (база) і з ним (зміна).

1. Затримка. Запуски йдуть по одному в порядку A B B A. Враховано найдовший запит за весь запуск.
2. Помилка запису. На 30-й секунді каталог закрито для запису. Дані мають з’явитися у файлі на 60-й.
3. Аварія. Дочірній процес зупинено посеред збереження, сервер убито. Новий сервер записує новіше значення.
   Після продовження старого процесу у файлі має лишитися новіше.
4. Завислий запис. Дочірній процес зупинено й не продовжено. Сервер має вийти й зберегти все сам.

Перевірки 2–4 йдуть одночасно, бо не вимірюють час запитів. Усе триває близько чотирьох хвилин.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes
import fcntl
import os
from pathlib import Path
import re
import select
import shutil
import signal
import struct
import subprocess
import tempfile
import time

KEY = 'HKLM\\Software\\CSRegistrySave'


def saved_tick(prefix):
    text = (prefix / 'system.reg').read_text(errors='replace')
    section = re.search(r'^\[Software\\\\(?:Wow6432Node\\\\)?CSRegistrySave\].*?(?=^\[|\Z)', text, re.M | re.S)
    tick = section and re.search(r'^"Tick"=dword:([0-9a-f]{8})$', section[0], re.M)
    return int(tick[1], 16) if tick else None


def environment(prefix):
    return dict(os.environ, WINEPREFIX=str(prefix), WINEDEBUG='-all', WINEDLLOVERRIDES='mscoree,mshtml=')


def finish(wine, env, timeout=60):
    subprocess.run([wine.parent / 'wineserver', '-w'], env=env, check=True, timeout=timeout)


def server_pid(prefix):
    """PID сервера, який тримає блокування свого каталогу. None, якщо сервера немає."""
    st = prefix.stat()
    lock = Path(f'/tmp/.wine-{os.getuid()}/server-{st.st_dev:x}-{st.st_ino:x}/lock')
    if not lock.exists():
        return None
    with lock.open('r+b') as file:
        answer = fcntl.fcntl(file, fcntl.F_GETLK, struct.pack('qqihh', 0, 1, 0, fcntl.F_WRLCK, 0))
    _, _, pid, kind, _ = struct.unpack('qqihh', answer)
    return pid if kind == fcntl.F_WRLCK else None


def children(pid):
    pids = (ctypes.c_int * 64)()
    count = ctypes.CDLL(None).proc_listchildpids(pid, pids, ctypes.sizeof(pids))
    return [p for p in pids[:max(count, 0)] if p]


def stop_saver(pid, folder):
    """Зупиняє дочірній процес, коли той уже пише тимчасовий файл. Пропускає збереження до запуску програми."""
    queue = select.kqueue()
    queue.control([select.kevent(pid, select.KQ_FILTER_PROC, select.KQ_EV_ADD | select.KQ_EV_CLEAR, select.KQ_NOTE_FORK)], 0)
    while True:
        if not queue.control(None, 1, 45):
            raise AssertionError('сервер не створив дочірній процес')
        ready, deadline = (folder / 'times').stat().st_size, time.monotonic() + 5
        while (saver := children(pid)) and time.monotonic() < deadline:
            if ready and list((folder / 'prefix').glob('reg*.tmp')):
                os.kill(saver[0], signal.SIGSTOP)
                return saver[0]
            time.sleep(.0005)
        if ready:
            raise AssertionError('дочірній процес завершився раніше, ніж його зупинено')


def program(wine, exe, env, folder, seconds, last):
    log = (folder / 'times').open('w')
    return subprocess.Popen([wine, exe, str(seconds), str(last)], env=env, cwd=folder, stdout=log, stderr=subprocess.DEVNULL)


def copy_prefix(root, name, template):
    folder = root / name
    folder.mkdir()
    subprocess.run(['/bin/cp', '-cRp', template, folder / 'prefix'], check=True)
    return folder, folder / 'prefix', environment(folder / 'prefix')


def measure(root, name, wine, exe, template):
    folder, prefix, env = copy_prefix(root, name, template)
    registry, start = prefix / 'system.reg', time.monotonic()
    stamp, saves = registry.stat().st_mtime_ns, []
    with program(wine, exe, env, folder, 36, 36) as process:
        while process.poll() is None:
            if time.monotonic() - start > 100:
                process.kill()
                raise TimeoutError(name)
            current = registry.stat().st_mtime_ns
            if current != stamp:
                stamp = current
                saves.append(round(time.monotonic() - start, 1))
            time.sleep(.02)
    finish(wine, env)
    rows = [line.split() for line in (folder / 'times').read_text().splitlines()]
    counts = [(int(row[1]), float(row[2])) for row in rows if row[0] == 'count']
    count, worst = counts[0] if counts else (0, 0)
    result = {'worst': worst, 'count': count, 'saves': saves, 'final': saved_tick(prefix)}
    print(f"{name}: найдовший запит {result['worst']:.1f} мс, запитів {result['count']}, збереження на {saves} с, "
          f"останнє значення {result['final']}", flush=True)
    if process.returncode or len(counts) != 1:
        raise AssertionError(f'{name}: програма завершилася з кодом {process.returncode}')
    if result['final'] != 36:
        raise AssertionError(f'{name}: втрачено останнє значення')
    if not any(25 < t < 40 for t in saves):
        raise AssertionError(f'{name}: немає періодичного збереження')
    if result['count'] < 5000:
        raise AssertionError(f'{name}: замало запитів для висновку')
    return result


def failed_write(root, wine, exe, template):
    folder, prefix, env = copy_prefix(root, 'locked', template)
    start, seen = time.monotonic(), {}
    try:
        with program(wine, exe, env, folder, 66, 20) as process:
            while process.poll() is None:
                t = time.monotonic() - start
                prefix.chmod(0o500 if 25 < t < 45 else 0o700)
                if saved_tick(prefix) == 20:
                    seen.setdefault('t', t)
                time.sleep(.2)
    finally:
        prefix.chmod(0o700)
    finish(wine, env)
    if not 45 < seen.get('t', 0) < 66:
        raise AssertionError(f"помилка запису: значення збережено на {seen.get('t')} с, очікувалося після 45-ї")
    if list(prefix.glob('reg*.tmp')):
        raise AssertionError('помилка запису: залишилися тимчасові файли')
    return f"помилка запису: повторне збереження на {seen['t']:.0f} с"


def crash(root, wine, exe, template):
    folder, prefix, env = copy_prefix(root, 'crash', template)
    with program(wine, exe, env, folder, 70, 1) as process:
        while not (pid := server_pid(prefix)):
            time.sleep(.05)
        saver = stop_saver(pid, folder)
        try:
            os.kill(pid, signal.SIGKILL)
            process.kill()
            process.wait()
            while server_pid(prefix):
                time.sleep(.05)
            # Без захисту новий сервер стартує, поки старий процес тримає старішу копію.
            newer = subprocess.Popen([wine, 'reg', 'add', KEY, '/v', 'Tick', '/t', 'REG_DWORD', '/d', '1000', '/f', '/reg:32'],
                                     env=env, cwd=folder, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            time.sleep(3)
            waited = newer.poll() is None
            if not waited:
                finish(wine, env)
        finally:
            os.kill(saver, signal.SIGCONT)
        if newer.wait(60):
            raise AssertionError('аварія: новий сервер не запустився')
    finish(wine, env)
    time.sleep(1)
    if saved_tick(prefix) != 1000:
        raise AssertionError(f'аварія: старіший запис замінив новіше значення, у файлі {saved_tick(prefix)}')
    if not waited:
        raise AssertionError('аварія: новий сервер не дочекався попереднього запису')
    return 'аварія: новий сервер дочекався запису, новіше значення збережено'


def stuck(root, wine, exe, template):
    folder, prefix, env = copy_prefix(root, 'stuck', template)
    with program(wine, exe, env, folder, 40, 40) as process:
        while not (pid := server_pid(prefix)):
            time.sleep(.05)
        saver = stop_saver(pid, folder)
        try:
            process.wait(60)
            start = time.monotonic()
            try:
                finish(wine, env, 20)
            except subprocess.TimeoutExpired:
                raise AssertionError('завислий запис: сервер не завершується') from None
            took = time.monotonic() - start
        finally:
            try:
                os.kill(saver, signal.SIGKILL)
            except ProcessLookupError:
                pass
    if saved_tick(prefix) != 40:
        raise AssertionError(f'завислий запис: у файлі {saved_tick(prefix)} замість 40')
    return f'завислий запис: сервер зупинив процес і вийшов за {took:.1f} с, усе збережено'


def check(root, args):
    exe = root / 'registry-save.exe'
    subprocess.run(['i686-w64-mingw32-gcc', '-O2', '-Wall', '-Werror', Path(__file__).with_name('registry-save.c'),
                    '-ladvapi32', '-o', exe], check=True)
    builds, errors = {'a': args.base, 'b': args.variant}, []

    def prepare(name):
        env = environment(root / name)
        subprocess.run([builds[name], 'cmd', '/c', 'exit'], env=env, check=True, timeout=180, stderr=subprocess.DEVNULL)
        finish(builds[name], env)
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(prepare, builds))
    if not args.only_safety:
        results = {name: measure(root, name, builds[name[0]], exe, root / name[0]) for name in ('a1', 'b1', 'b2', 'a2')}
        for a, b in (('a1', 'b1'), ('a2', 'b2')):
            if results[b]['worst'] > .5*results[a]['worst']:
                errors.append(f'{a} → {b}: найдовший запит зменшився менше ніж удвічі')
            if results[b]['count'] < .95*results[a]['count']:
                errors.append(f'{a} → {b}: запитів стало менше')
    with ThreadPoolExecutor(3) as pool:
        for job in [pool.submit(test, root, args.variant, exe, root / 'b') for test in (failed_write, crash, stuck)]:
            try:
                print(job.result(), flush=True)
            except AssertionError as error:
                errors.append(str(error))
    if errors:
        raise SystemExit('RED\n' + '\n'.join(errors))
    print('GREEN')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('base', type=Path)
    parser.add_argument('variant', type=Path)
    parser.add_argument('--only-safety', action='store_true', help='Лише перевірки 2–4, близько хвилини')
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
