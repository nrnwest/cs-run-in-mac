import argparse
import hashlib
import json
import tempfile
from pathlib import Path


def manifest(run):
    build = run / 'build'
    entries = {}
    extensions = {'.dll', '.drv', '.exe', '.sys', '.ocx', '.cpl', '.acm',
                  '.so', '.dylib', '.win16', '.tlb', '.fon', '.ttf'}
    for path in build.rglob('*'):
        name = path.relative_to(build).as_posix()
        if path.is_symlink():
            entries[name] = 'link:' + str(path.readlink())
        elif path.is_file() and (path.suffix.lower() in extensions or
                                 name in {'loader/wine', 'loader/wine-preloader',
                                          'server/wineserver', 'wine'}):
            digest = hashlib.sha256()
            with path.open('rb') as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b''):
                    digest.update(block)
            entries[name] = digest.hexdigest()
    return entries


def inspect_pe(path):
    data = bytearray(path.read_bytes())
    if len(data) < 64 or data[:2] != b'MZ':
        return None
    header = int.from_bytes(data[60:64], 'little')
    optional = header + 24
    size = int.from_bytes(data[header + 20:header + 22], 'little')
    if header < 64 or data[header:header + 4] != b'PE\0\0':
        return None
    if size < 68 or optional + size > len(data):
        return None
    if data[optional:optional + 2] not in (b'\x0b\x01', b'\x0b\x02'):
        return None
    timestamp = data[header + 8:header + 12]
    data[header + 8:header + 12] = bytes(4)
    data[optional + 64:optional + 68] = bytes(4)
    return timestamp, data


def diagnose(first, second, changed):
    pe_count = timestamps = paths = other = 0
    examples = []
    left_path = bytes(first.absolute())
    right_path = bytes(second.absolute())
    for name in changed:
        left = inspect_pe(first / 'build' / name)
        right = inspect_pe(second / 'build' / name)
        if left is None or right is None:
            continue
        pe_count += 1
        timestamps += left[0] != right[0]
        a, b = left[1], right[1]
        if left_path in a and right_path in b:
            paths += 1
            a = a.replace(left_path, b'<BUILD>')
            b = b.replace(right_path, b'<BUILD>')
        if a != b:
            other += 1
            if len(examples) < 3:
                examples.append(name)
    print(f'Змінені пари PE: {pe_count}')
    print(f'PE з різним часом COFF: {timestamps}')
    print(f'PE зі шляхами обох збірок: {paths}')
    print(f'PE з іншими відмінностями: {other}')
    for name in examples:
        print(f'Додаткова перевірка: {name}')


def main():
    parser = argparse.ArgumentParser(description='Порівняння артефактів Wine')
    parser.add_argument('first', type=Path)
    parser.add_argument('second', type=Path)
    args = parser.parse_args()
    for run in (args.first, args.second):
        loader = run / 'build/loader/wine'
        if not loader.is_file() or loader.is_symlink():
            parser.error(f'Відсутній звичайний файл {loader}')
    if (args.first / 'build').samefile(args.second / 'build'):
        parser.error('Потрібні дві окремі збірки')
    first = manifest(args.first)
    second = manifest(args.second)
    output = Path(tempfile.mkdtemp(prefix='comparison-', dir=args.first.parent))
    print(output)
    for name, entries in [('first', first), ('second', second)]:
        path = output / (name + '.json')
        path.write_text(json.dumps(entries, indent=2, sort_keys=True) + '\n')
    print(f'Артефактів: {len(first)} та {len(second)}')
    differences = []
    changed = []
    for name in sorted(first.keys() | second.keys()):
        if name not in first:
            differences.append('+ ' + name)
        elif name not in second:
            differences.append('- ' + name)
        elif first[name] != second[name]:
            differences.append('* ' + name)
            if not first[name].startswith('link:') and not second[name].startswith('link:'):
                changed.append(name)
    (output / 'differences.txt').write_text(''.join(line + '\n' for line in differences))
    print(f'Розбіжностей: {len(differences)}')
    if differences:
        diagnose(args.first, args.second, changed)
        print('\n'.join(differences[:10]))
        raise SystemExit(1)


if __name__ == '__main__':
    main()
