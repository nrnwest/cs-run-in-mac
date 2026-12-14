"""Перевірити серію патчів Wine і застосувати її до чистого дерева."""
import hashlib
import re
import subprocess


def verified_series(directory, entries):
    names = [entry['file'] for entry in entries]
    if (not names or len(set(names)) != len(names)
            or any(not re.fullmatch(r'[0-9]{4}-[a-zA-Z0-9._-]+\.patch', n) for n in names)
            or (directory / 'series').read_text().splitlines() != names):
        raise ValueError('Порядок або назви у series не збігаються із sources.lock')
    verified = []
    for entry in entries:
        path = directory / entry['file']
        if path.is_symlink():
            raise ValueError(f'Патч є символічним посиланням: {path.name}')
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != entry['sha256']:
            raise ValueError(f'Не збігається SHA-256 патча {path.name}')
        verified.append((path.name, data))
    return verified


def apply_series(source, directory, entries, env, log):
    verified = verified_series(directory, entries)
    for name, data in verified:
        print(f'Патч: {name}', file=log, flush=True)
        subprocess.run(['/usr/bin/git', 'apply', '--whitespace=error', '-'],
                       cwd=source, input=data, env=env, check=True, stdout=log, stderr=log)
