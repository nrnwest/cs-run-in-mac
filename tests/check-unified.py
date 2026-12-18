"""Перевірити модулі DXMT та незмінність файлів 32-бітного Wine."""
import argparse
import hashlib
from pathlib import Path
import subprocess


def digest(path):
    return hashlib.sha256(path.read_bytes()).digest()


def check(runtime, prefix, original):
    libraries = runtime / 'lib/wine'
    old = original / 'lib/wine'
    native = libraries / 'x86_64-unix'
    for name in ('d3d11.dll', 'dxgi.dll', 'winemetal.dll', 'd3d10core.dll'):
        dll = libraries / 'x86_64-windows' / name
        with dll.open('rb') as binary:
            binary.seek(64)
            if binary.read(16) != b'Wine builtin DLL':
                raise SystemExit(f'{name} — немає позначки вбудованого модуля Wine')
        if digest(dll) != digest(prefix / 'drive_c/windows/system32' / name):
            raise SystemExit(f'{name} — копія у prefix відрізняється')
    for driver in ['winemac.so', 'winemetal.so']:
        subprocess.run(['codesign', '--verify', '--strict', native / driver], check=True)
    subprocess.run(['sh', Path(__file__).with_name('check-dxmt-driver.sh'), native / 'winemac.so'], check=True)
    subprocess.run(['diff', '-rq', old / 'i386-windows', libraries / 'i386-windows'], check=True)
    if digest(native / 'opengl32.so') != digest(old / 'x86_64-unix/opengl32.so'):
        raise SystemExit('Модуль OpenGL відрізняється від початкового')
    print('DXMT, i386 та OpenGL перевірено')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('runtime', 'prefix', 'original'):
        parser.add_argument(key, type=Path)
    check(**vars(parser.parse_args()))
