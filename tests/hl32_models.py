"""Оцінити кількість пар sin/cos на сусідніх кадрах локальних моделей GoldSrc v10."""
from collections import Counter
import math
from pathlib import Path
import struct
import sys


def axis(data, start, index, frames):
    offset, = struct.unpack_from('<H', data, start + 6 + index*2)
    if not offset:
        return [0]*frames
    pos = start + offset
    result = []
    while len(result) < frames:
        valid, total = struct.unpack_from('BB', data, pos)
        if not 0 < valid <= total:
            raise ValueError('Некоректна довжина серії')
        values = struct.unpack_from(f'<{valid}h', data, pos + 2)
        result.extend(values)
        result.extend([values[-1]]*(total-valid))
        pos += 2*(valid+1)
    return result[:frames]


def rotation(angles):
    a, b, c = map(math.sin, angles)
    x, y, z = map(math.cos, angles)
    return a*y*z-x*b*c, x*b*z+a*y*c, x*y*c-a*b*z, x*y*z+a*b*c


def count_pairs(angles):
    counts = Counter()
    for left, right in zip(angles, angles[1:]):
        if left != right:
            dot = abs(sum(x*y for x, y in zip(rotation(left), rotation(right))))
            if 2**-26 <= dot < 1-1e-6:
                counts['acos'] += 1
        for current in (left, right) if left != right else (left,):
            counts['pairs'] += 3
            counts['zero'] += current.count(0)
    return counts


def profile(data):
    if data[:8] != b'IDST\x0a\x00\x00\x00':
        raise ValueError('Потрібна модель GoldSrc v10')
    bones, base = struct.unpack_from('<2i', data, 140)
    sequences, table, groups = struct.unpack_from('<3i', data, 164)
    if not (0 < bones <= 128 and 0 < sequences <= 2048 and groups == 1
            and 0 <= base <= len(data)-112*bones and 0 <= table <= len(data)-176*sequences):
        raise ValueError('Непідтримувана таблиця кісток або рухів')
    counts = Counter()
    for index in range(sequences):
        entry = table + 176*index
        frames, = struct.unpack_from('<i', data, entry+56)
        blends, start = struct.unpack_from('<2i', data, entry+120)
        group, = struct.unpack_from('<i', data, entry+156)
        if not (0 < frames <= 4096 and 0 < blends <= 9 and group == 0
                and 0 <= start <= len(data)-12*bones*blends):
            raise ValueError('Непідтримувана послідовність руху')
        counts['steps'] += (frames-1)*blends
        for bone in range(bones):
            default = struct.unpack_from('<3f', data, base + 112*bone + 76)
            scale = struct.unpack_from('<3f', data, base + 112*bone + 100)
            for blend in range(blends):
                pos = start + 12*(blend*bones + bone)
                axes = [axis(data, pos, k, frames) for k in range(3)]
                angles = [tuple((default[k]+scale[k]*v[k])/2 for k in range(3))
                          for v in zip(*axes)]
                counts.update(count_pairs(angles))
    return counts


if __name__ == '__main__':
    files = sorted(Path(sys.argv[1]).glob('*/*.mdl'))
    if not files:
        raise SystemExit('Моделей не знайдено')
    result = Counter()
    for path in files:
        result.update(profile(path.read_bytes()))
    print(len(files), dict(result))
