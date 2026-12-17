"""Зіставити піки i386 з моментами запису реєстру та експортувати зведення."""
import csv
from pathlib import Path
import sys


def intervals(rows, writes):
    groups = {}
    peaks = {}
    end = 0
    for line in writes:
        when, name = line.split()
        t = float(when)
        tick = 30*round(t/30)
        if tick and abs(t-tick) <= 3:
            groups.setdefault(tick, set()).add(name)
    for line in rows:
        row = line.split()
        if row[0] not in ('math', 'slow'):
            continue
        t = float(row[2])
        if row[0] == 'math':
            end = max(end, t)
        tick = 30*round(t/30)
        if tick == 0 or abs(t-tick) > 3:
            continue
        values = peaks.setdefault(tick, [0.]*5)
        if row[0] == 'math':
            values[3] = max(values[3], float(row[3]))
            values[4] = max(values[4], float(row[4]))
        else:
            index = {'1': 0, '2': 1, '3': 2}[row[1]]
            values[index] = max(values[index], float(row[3]))
    if end < 33:
        raise ValueError('Немає повного інтервалу')
    result = []
    for tick in range(30, int(end-3)+1, 30):
        if tick not in peaks or not peaks[tick][3]:
            raise ValueError(f'Відсутній вимір на {tick} с')
        files = groups.get(tick, set())
        kind = 'system' if 'system.reg' in files else 'user' if files else 'none'
        result.append([tick, kind, *peaks[tick]])
    return result


if __name__ == '__main__':
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['run', 'second', 'write', 'registry_ms', 'foreground_ms',
                     'counter_ms', 'math_ms', 'interval_ms'])
    for folder in map(Path, sys.argv[1:]):
        with (folder / 'times').open() as times, (folder / 'writes').open() as writes:
            for group in intervals(times, writes):
                writer.writerow([folder.name, *group])
