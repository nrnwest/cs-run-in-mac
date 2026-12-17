"""Перевірити бюджет кадру на фіксованій ділянці локального timedemo."""
import argparse
import csv
import math
import statistics
from pathlib import Path


def profile_quartiles(rows, lower, upper):
    selected = sorted((r for r in rows if lower <= int(r['calls']) < upper),
                      key=lambda r: int(r['frame_us']))
    size = len(selected) // 4
    if not size:
        raise ValueError('Недостатньо кадрів для квартилів')

    def describe(group):
        result = dict(frames=size)
        for key in ('calls', 'frame_us', 'swap_us', 'batch_ns', 'be_ns', 'indexed_ns', 'array_ns'):
            scale = 1000 if key.endswith('_ns') else 1
            result[key.replace('_ns', '_us')] = round(statistics.mean(int(r[key]) for r in group) / scale)
        return result

    return describe(selected[:size]), describe(selected[-size:])


def load_window(path, skip, count):
    with path.open() as stream:
        rows = list(csv.DictReader(stream))[skip:]
    start = next((i for i in range(len(rows) - 4)
                  if all(int(r['calls']) > 40000 for r in rows[i:i+5])), None)
    if start is None or start + count > len(rows):
        raise ValueError('Недостатньо кадрів')
    window = rows[start:start+count]
    if any(r['foreground'] != '1' for r in window):
        raise ValueError('Гра втратила фокус')
    return window, start + skip


def batch_phases(rows):
    def fill(row):
        return int(row['fill_us']) + int(row.get('arrayfill_us', 0))

    for row in rows:
        parts = fill(row) + int(row['free_us'])
        if not 0 <= int(row['gaps_us']) - parts <= 2:
            raise ValueError('Некоректна сума проміжків між викликами')
    result = {key: round(statistics.mean(int(row[key]) for row in rows))
              for key in ('outer_us', 'direct_us', 'gaps_us',
                          'free_us', 'texture_us', 'batches', 'indexed_draws')}
    result['fill_us'] = round(statistics.mean(fill(row) for row in rows))
    result['boundary_us'] = round(statistics.mean(
        int(row['outer_us']) - int(row['batch_ns']) / 1000 for row in rows))
    return result


def mansion_windows(path, skip):
    rows, start = load_window(path, skip, 6500)
    return [summarize(rows[left:right], start + left)
            for left, right in ((2085, 2222), (4413, 4500))]


def measure(path, skip, count, profile=None):
    rows, start = load_window(path, skip, count)
    return summarize(rows, start, profile)


def summarize(window, start, profile=None):
    count = len(window)
    times = sorted(int(r['frame_us']) for r in window)
    if times[0] <= 0:
        raise ValueError('Некоректна тривалість кадру')
    worst = times[-math.ceil(count/100):]
    p95 = times[math.ceil(.95*count)-1]
    within_budget = p95 * 120 <= 1000000 and sum(worst) * 120 <= 1000000 * len(worst)
    result = dict(within_budget=within_budget, start=start, frames=count, fps=round(1e6/statistics.mean(times), 2),
                low1=round(1e6/statistics.mean(worst), 2),
                p95=p95, p99=times[math.ceil(.99*count)-1],
                over20=sum(t > 20000 for t in times),
                calls=round(statistics.mean(int(r['calls']) for r in window)))
    if 'fill_us' in window[0]:
        result['phases'] = batch_phases(window)
    if profile:
        result['fast'], result['slow'] = profile_quartiles(window, *profile)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=Path)
    parser.add_argument('--skip', type=int, default=0)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--mansion', action='store_true', help='Перевірити два провали на aim_mansion2')
    mode.add_argument('--frames', type=int, choices=[2400, 5000, 6500])
    parser.add_argument('--profile', nargs=2, type=int, metavar=('MIN', 'MAX'),
                        help='Порівняти квартилі за кількістю викликів у діагностичному CSV')
    args = parser.parse_args()
    if args.mansion and args.profile:
        parser.error('--profile потребує --frames')
    results = (mansion_windows(args.csv, args.skip) if args.mansion else
               [measure(args.csv, args.skip, args.frames, args.profile)])
    for result in results:
        print(result)
    if not all(result['within_budget'] for result in results):
        raise SystemExit('RED — перевищено бюджет 120 FPS')
    print('GREEN')
