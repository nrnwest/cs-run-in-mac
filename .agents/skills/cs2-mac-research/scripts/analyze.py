import argparse
from datetime import datetime
import json
import math
from pathlib import Path
import re
from statistics import mean


HUD = re.compile(r"^(\d{4}-\d\d-\d\d) (\d\d:\d\d:\d\d\.\d+) wine\[(\d+):\d+\] metal-HUD: (.+)$")


def seconds(value):
    fmt = "%H:%M:%S.%f" if "." in value else "%H:%M:%S"
    t = datetime.strptime(value, fmt)
    return t.hour * 3600 + t.minute * 60 + t.second + t.microsecond / 1e6


def window(path):
    if not path:
        return 0, 86400
    data = json.loads(path.read_text())
    if not isinstance(data, list) or len(data) < 2:
        raise ValueError("Очікується масив із початком та кінцем сеансу")
    start, end = map(seconds, data[:2])
    if end <= start:
        raise ValueError("Потрібен один сеанс у межах доби")
    return start, end


def read_hud(path, start, end):
    rows = []
    intervals = []
    previous = identity = None
    first_errors = last_errors = timing_gaps = 0
    with path.open(errors="replace") as stream:
        for number, line in enumerate(stream, 1):
            if "metal-HUD:" not in line:
                continue
            match = HUD.fullmatch(line.strip())
            if not match:
                raise ValueError(f"Невідомий формат HUD у рядку {number}")
            date, stamp, pid, payload = match.groups()
            if identity and identity != (date, pid):
                raise ValueError("У журналі змінився PID або дата")
            identity = date, pid
            t = seconds(stamp)
            index, *values = payload.split(",")
            index = int(index)
            data = list(map(float, values))
            if (index < 0 or len(data) < 4 or len(data) % 2
                    or any(not math.isfinite(x) or x < 0 for x in data)
                    or any(x == 0 for x in data[2::2])):
                raise ValueError(f"Некоректні дані HUD у рядку {number}")
            pairs = list(zip(data[2::2], data[3::2]))
            if previous:
                last, serial, count = previous
                if t <= last or index <= serial:
                    raise ValueError("Порушено порядок записів HUD")
                if t >= start and last < end:
                    first_errors += index - serial != count
                    last_errors += index - serial != len(pairs)
                    timing_gaps += abs((t - last) * 1000 - sum(data[2::2])) > 4
            previous = t, index, len(pairs)
            for interval, gpu in reversed(pairs):
                left, right = round(t - interval / 1000, 6), round(t, 6)
                if left < end and right > start:
                    intervals.append((left, right))
                if start <= right < end:
                    rows.append((interval, gpu, round(t, 6)))
                t -= interval / 1000
    if not rows:
        raise ValueError("У вибраному інтервалі немає кадрів")
    return rows, min(first_errors, last_errors), timing_gaps, intervals


def read_power(path, start, end, warnings):
    rows = []
    for line in path.read_text().splitlines():
        fields = line.split()
        if len(fields) != 12:
            raise ValueError("Очікується 12 полів у журналі енергії")
        wall = seconds(fields[0])
        if not start <= wall <= end:
            continue
        t = float(fields[1])
        counters = list(map(int, fields[2:]))
        energy, memory, process = counters[3], counters[8], counters[9]
        if not math.isfinite(t) or min(counters) < 0:
            raise ValueError("Некоректний лічильник")
        if rows:
            last, prev, old, _, marker = rows[-1]
            if wall < last or t <= prev or energy < old or marker != process:
                raise ValueError("Змінився процес, час або лічильник енергії")
            if t - prev > 3 or abs((wall - last) - (t - prev)) > 1:
                warnings.add("Є розрив у часовій шкалі енергії")
        rows.append((wall, t, energy, memory, process))
    if len(rows) < 2:
        raise ValueError("Потрібні принаймні два виміри енергії")
    duration = rows[-1][1] - rows[0][1]
    joules = (rows[-1][2] - rows[0][2]) / 1e9
    if (start, end) != (0, 86400) and (rows[0][0] != start or rows[-1][0] != end):
        warnings.add("Межі вимірів енергії та вибраного інтервалу різні")
    return dict(start=rows[0][0], end=rows[-1][0], cpu_w=joules / duration, cpu_j=joules, seconds=duration,
                peak_footprint_bytes=max(row[3] for row in rows))


def frame_stats(rows):
    frames, gpu, _ = zip(*rows)
    ordered = sorted(frames)
    n = len(frames)
    duration = math.fsum(frames) / 1000
    return dict(frames=n, seconds=duration, fps=n / duration,
                low_1_fps=1000 / mean(ordered[-math.ceil(n / 100):]),
                p99_ms=ordered[math.ceil(0.99 * n) - 1], max_ms=ordered[-1],
                over_12_5=sum(x > 12.5 for x in frames),
                ge_50=sum(x >= 50 for x in frames), ge_100=sum(x >= 100 for x in frames),
                gpu_mean_ms=mean(gpu))


def analyze(args):
    start, end = window(args.session)
    rows, ids, gaps, intervals = read_hud(args.log, start, end)
    hud = frame_stats(rows)
    coverage = session_fps = None
    if args.session:
        covered = 0.0
        edge = start
        contiguous = True
        for left, right in sorted(intervals):
            contiguous &= left == edge and right <= end
            covered += max(0.0, min(end, right) - max(edge, left))
            edge = max(edge, right)
        coverage = covered / (end - start)
        if not ids and not gaps and contiguous and edge == end:
            session_fps = len(intervals) / (end - start)
    warnings = set()
    power = read_power(args.power, start, end, warnings) if args.power else None
    if power:
        first = min(t - interval / 1000 for interval, _, t in rows)
        last = max(t for _, _, t in rows)
        if abs(first - power["start"]) > .05 or abs(last - power["end"]) > .05:
            warnings.add("Часові межі HUD та енергії зміщені")
        if last <= power["start"] or first >= power["end"]:
            raise ValueError("Журнали не мають спільного інтервалу")
        if not args.session:
            lo, hi = max(round(first, 6), power["start"]), min(last, power["end"])
            power = read_power(args.power, lo, hi, warnings)
        aligned = [row for row in rows if round(row[2] - row[0] / 1000, 6) >= power["start"]
                   and row[2] <= power["end"]]
        if not aligned:
            raise ValueError("У спільному інтервалі немає повних кадрів")
        if len(aligned) != len(rows):
            warnings.add("Відкинуто кадри поза межами вимірів енергії")
        rows = aligned
    stats = frame_stats(rows) if power else hud
    duration = stats["seconds"]
    if ids or gaps:
        warnings.add("Перевірте нумерацію та час пакетів HUD")
    if args.session and abs(duration - (end - start)) > 0.05:
        warnings.add("Сума інтервалів кадрів відрізняється від тривалості сеансу")
    if power and abs(power["seconds"] - duration) > 0.05:
        warnings.add("Тривалість вимірів енергії та кадрів різна")
    return dict(**stats, hud=hud, coverage=coverage, session_fps=session_fps,
                id_gaps=ids, timing_gaps=gaps, power=power, warnings=sorted(warnings))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Аналіз журналу Metal HUD для CS2")
    parser.add_argument("log", type=Path)
    parser.add_argument("--session", type=Path)
    parser.add_argument("--power", type=Path)
    try:
        print(json.dumps(analyze(parser.parse_args()), ensure_ascii=False, allow_nan=False, indent=2))
    except (ValueError, TypeError, OSError, ArithmeticError) as error:
        parser.error(str(error))
