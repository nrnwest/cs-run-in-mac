"""Перевірити точність і час розрахунку ваг у двох парах вимірів."""
import math
from pathlib import Path
import statistics
import struct
import sys


def check_values(base, variant):
    left, right = [(p / 'sample.bin').read_bytes() for p in (base, variant)]
    n = 131073 + 65536 + 16 + 3
    if len(left) != n * 24 or len(right) != n * 24:
        raise ValueError('Неповні дані')
    worst = changed = 0
    for i in range(n):
        pos = i * 24
        x, old, _ = struct.unpack_from('<ddd', left, pos)
        new = struct.unpack_from('<d', right, pos + 8)[0]
        if left[pos:pos+8] != right[pos:pos+8] or left[pos+16:pos+24] != right[pos+16:pos+24]:
            raise ValueError(f'Вхід або сума ваг відрізняються для {x}')
        if left[pos+8:pos+16] != right[pos+8:pos+16]:
            if not 2**-26 <= x < 1 or i >= n - 3:
                raise ValueError(f'Змінився резервний шлях для {x}')
            changed += 1
        if 2**-26 <= x < 1 and i < n - 3:
            if not math.isfinite(new) or struct.pack('<f', old) != struct.pack('<f', new):
                raise ValueError(f'Змінився float для {x}')
            ref = math.acos(x)
            worst = max(worst, abs(ref-new)/math.ulp(ref))
    print('Рядки, зміни double, максимум ULP', n, changed, worst)
    if worst > 1:
        raise ValueError('Похибка понад 1 ULP')


def times(path):
    data = list(map(float, (path / 'times').read_text().split()))
    if len(data) != 33 or not all(0 < x < math.inf for x in data):
        raise ValueError('Помилка часу')
    return [statistics.median(data[i+2:i+11]) for i in (0, 11, 22)]


root = Path(sys.argv[1])
passed = True
for a, b in [('a1', 'b1'), ('a2', 'b2')]:
    mixed = sys.argv[2] == '--mixed'
    if mixed:
        data = (root / a / 'mixed.bin').read_bytes()
        if len(data) != 360 or data != (root / b / 'mixed.bin').read_bytes():
            raise ValueError('Не збігаються результати змішаного тесту')
    else:
        check_values(root / a, root / b)
    old, new = times(root / a), times(root / b)
    print(a, old, b, new)
    if mixed:
        passed &= new[2] <= 0.9*old[2] and new[1] <= 1.05*old[1]
        continue
    passed &= all(y <= 0.8*x for x, y in zip(old[1:], new[1:]))
if not passed and mixed:
    raise SystemExit('RED — виграш змішаного тесту менше 10% або регресія понад 5%')
if not passed:
    raise SystemExit('RED — час обчислення ваг знизився менш ніж на 20%')
print('GREEN — обидві пари пройшли перевірку')
