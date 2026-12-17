"""Перевірити бюджет кадру на фіксованій ділянці локального timedemo."""
import argparse
import csv
import math
import statistics
from pathlib import Path


def measure(path, skip, count):
    with path.open() as stream:
        rows = list(csv.DictReader(stream))[skip:]
    start = next((i for i in range(len(rows) - 4)
                  if all(int(r['calls']) > 40000 for r in rows[i:i+5])), None)
    if start is None or start + count > len(rows):
        raise ValueError('Недостатньо кадрів')
    window = rows[start:start+count]
    if any(r['foreground'] != '1' for r in window):
        raise ValueError('Гра втратила фокус')
    times = sorted(int(r['frame_us']) for r in window)
    if times[0] <= 0:
        raise ValueError('Некоректна тривалість кадру')
    worst = times[-math.ceil(count/100):]
    p95 = times[math.ceil(.95*count)-1]
    within_budget = p95 * 120 <= 1000000 and sum(worst) * 120 <= 1000000 * len(worst)
    return dict(within_budget=within_budget, start=start+skip, frames=count, fps=round(1e6/statistics.mean(times), 2),
                low1=round(1e6/statistics.mean(worst), 2),
                p95=p95, p99=times[math.ceil(.99*count)-1],
                over20=sum(t > 20000 for t in times),
                calls=round(statistics.mean(int(r['calls']) for r in window)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=Path)
    parser.add_argument('--skip', type=int, default=0)
    parser.add_argument('--frames', type=int, choices=[2400, 5000, 6500], required=True)
    args = parser.parse_args()
    result = measure(args.csv, args.skip, args.frames)
    print(result)
    if not result['within_budget']:
        raise SystemExit('RED — перевищено бюджет 120 FPS')
    print('GREEN')
