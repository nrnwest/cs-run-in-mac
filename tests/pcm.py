"""Порівняти два записи стерео float32 до виходу на пристрій."""
from array import array
import argparse
import math
from pathlib import Path


def compare(before, after, rate):
    if rate <= 0 or len(before) != len(after) or len(before) % 2 or len(before) < 4 * rate:
        raise ValueError('Перевірте довжину записів і частоту стерео')
    for data in (before, after):
        if not any(data) or any(not math.isfinite(x) or abs(x) > 1 for x in data):
            raise ValueError('Запис містить тишу або недопустиму амплітуду')
    errors = sorted(abs(x - y) * 32768 for x, y in zip(before, after))
    return errors[int(.999 * len(errors))], errors[-1]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rate', type=int)
    parser.add_argument('before', type=Path)
    parser.add_argument('after', type=Path)
    args = parser.parse_args()
    try:
        p999, peak = compare(array('f', args.before.read_bytes()), array('f', args.after.read_bytes()), args.rate)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f'P99,9 {p999:.6f}, максимум {peak:.6f}')
    if p999 > .5 or peak > 2:
        raise SystemExit('Різниця перевищує допустиму похибку PCM')
