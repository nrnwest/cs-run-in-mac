"""Порівняти результати 32-бітних функцій Wine з контрольною збіркою."""
import math
from pathlib import Path
import statistics
import struct
import sys


def load(directory):
    data = (directory / 'trig.bin').read_bytes()
    if len(data) != 131088 * 32:
        raise ValueError('Неповна вибірка')
    return struct.iter_unpack('<dddd', data)


def compare(control, candidate):
    changed = 0
    worst = 0
    for (x, s, c, r), (y, u, v, t) in zip(load(control), load(candidate)):
        if struct.pack('<d', x) != struct.pack('<d', y):
            raise ValueError('Аргументи відрізняються')
        if struct.pack('<d', r) != struct.pack('<d', t):
            raise ValueError(f'Змінився sqrt для {x}')
        for old, new, func in ((s, u, math.sin), (c, v, math.cos)):
            if struct.pack('<d', old) != struct.pack('<d', new):
                changed += 1
                if not 2**-26 <= abs(x) <= math.pi:
                    raise ValueError(f'Змінився резервний шлях для {x}')
            if struct.pack('<f', old) != struct.pack('<f', new):
                raise ValueError(f'Результат float змінився для {x}')
            if 2**-26 <= abs(x) <= math.pi:
                ref = func(x)
                if not math.isfinite(new):
                    raise ValueError(f'Некоректний результат для {x}')
                worst = max(worst, abs(new-ref)/math.ulp(ref))
    print('Змін double', changed, 'максимальна похибка в ULP', worst)
    if worst > 1:
        raise SystemExit('Похибка перевищує 1 ULP')
    times = list(map(float, (candidate / 'times').read_text().split()))
    if len(times) != 33 or not all(0 < t < math.inf for t in times):
        raise ValueError('Некоректний час')
    medians = [statistics.median(times[i+2:i+11]) for i in (0, 11, 22)]
    print('Медіани, мс для π/4, π, sqrt', medians)
    if any(t >= limit for t, limit in zip(medians, (1000/120, 1000/120, 1))):
        raise SystemExit('RED — перевищено бюджет для 32768 обчислень')


if __name__ == '__main__':
    compare(Path(sys.argv[1]), Path(sys.argv[2]))
