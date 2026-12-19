"""Порівняти тривалість кадрів в активному й фоновому вікні."""
import argparse
import csv
import math
from pathlib import Path
from statistics import mean


def summarize(rows, foreground):
    selected = [row for row in rows if row['foreground'] == foreground and row['frame_us'] > 0]
    if not selected:
        return {}
    times = sorted(row['frame_us'] for row in selected)
    slow = [row for row in selected if row['frame_us'] > 20000]
    result = dict(frames=len(times), fps=round(1000000 / mean(times), 1),
                  p95_ms=times[math.ceil(0.95 * len(times)) - 1] / 1000,
                  over_20ms=len(slow))
    if slow:
        for name in ('batch_flush', 'previous_write'):
            if all(name + '_us' in row for row in slow):
                result['slow_' + name + '_ms'] = round(mean(r[name + '_us'] for r in slow) / 1000, 3)
        for name in ('swap', 'sync'):
            result['slow_' + name + '_ms'] = round(mean(r[name + '_us'] for r in slow) / 1000, 3)
        result['slow_other_ms'] = round(mean(r['frame_us'] - r['swap_us'] - r['sync_us']
                                             - r.get('batch_flush_us', 0) - r.get('previous_write_us', 0)
                                             for r in slow) / 1000, 3)
    return result


def read(path):
    with path.open() as stream:
        for row in csv.DictReader(stream):
            if all(row.values()) and None not in row:
                yield {k: int(v) for k, v in row.items()}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('log', type=Path)
    parser.add_argument('--seconds', type=int)
    args = parser.parse_args()
    frames = list(read(args.log))
    if args.seconds and frames:
        end = frames[-1]['tick_ms']
        frames = [r for r in frames if (end - r['tick_ms']) % 2**32 < args.seconds * 1000]
    for focus, label in ((1, 'Активна гра'), (0, 'У фоні')):
        print(label, summarize(frames, focus))
