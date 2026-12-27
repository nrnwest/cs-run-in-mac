"""Перевірити обидві гри за журналом Steam і кадрами з тестового prefix."""
import argparse
import csv
from datetime import datetime
import re
import sys
from pathlib import Path
from statistics import mean

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('prefix', type=Path)
mode = parser.add_mutually_exclusive_group(required=True)
mode.add_argument('--archive', action='store_true', help='Перевірити останній запуск в архіві')
mode.add_argument('--since', type=datetime.fromisoformat, help='Локальний час перед запуском у форматі ISO')
args = parser.parse_args()
drive = args.prefix / 'drive_c'
log = (drive / 'Program Files (x86)/Steam/logs/gameprocess_log.txt').read_text(errors='replace')
for app, mod, level in [('10', 'cstrike', 'de_dust2'), ('80', 'czero', 'de_dust2_cz')]:
    entries = list(re.finditer(rf'AppID {app} adding PID (\d+) as a tracked process .*?\\hl\.exe".*', log))
    if args.since:
        recent = []
        for entry in entries:
            line = log[log.rfind('\n', 0, entry.start()) + 1:entry.start()]
            stamp = re.search(r'\[(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)\]', line)
            if not stamp:
                sys.exit(f'{mod} — невідомий час запуску')
            if datetime.fromisoformat(stamp[1]).timestamp() >= args.since.timestamp():
                recent.append(entry)
        if len(recent) != 1:
            sys.exit(f'{mod} — очікувався один новий запуск, знайдено {len(recent)}')
        entries = recent
    if not entries:
        sys.exit(f'{mod} — Steam не запустив hl.exe')
    launch = entries[-1]
    pid = launch[1]
    if not re.search(rf'-game {mod}\b.*\+map {level}\b', launch[0]):
        sys.exit(f'{mod} — перевірте аргументи карти')
    session = log[launch.end():]
    finish = re.search(rf'AppID {app} no longer tracking PID {pid}, exit code (-?\d+)\b', session)
    if not finish or int(finish[1]) != 0:
        sys.exit(f'{mod} — немає штатного завершення')
    session = session[:finish.start()]
    if re.search(rf'AppID {app} adding PID {pid}\b', session):
        sys.exit(f'{mod} — повторна реєстрація PID')
    if not re.search(rf'game server initiate \[{app}\]', session):
        sys.exit(f'{mod} — немає події запуску карти')
    files = list(drive.glob(f'CSMac-frames-{pid}-*.csv'))
    if len(files) != 1:
        sys.exit(f'{mod} — потрібен один CSV для PID {pid}')
    prefix = log[log.rfind('\n', 0, launch.start()) + 1:launch.start()]
    stamp = re.search(r'\[(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)\]', prefix)
    if not stamp or files[0].stat().st_mtime < datetime.fromisoformat(stamp[1]).timestamp():
        sys.exit(f'{mod} — немає підтвердження часу CSV')
    with files[0].open() as stream:
        rows = list(csv.DictReader(stream))
    active = [int(r['frame_us']) for r in rows if r['foreground'] == '1'
              and int(r['frame_us']) > 0 and int(r['batches']) > 0 and r['stream_enabled'] == '1']
    if len(active) < 100:
        sys.exit(f'{mod} — замало активних кадрів OpenGL')
    print(f'{mod} — {len(active)} кадрів із пакетами OpenGL, {1e6 / mean(active):.1f} FPS')
