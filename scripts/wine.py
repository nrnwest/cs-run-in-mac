import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

if __package__:
    from .patches import apply_series
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from patches import apply_series

REPO = Path(__file__).resolve().parents[1]


def check_hash(path, spec):
    if hashlib.sha256(path.read_bytes()).hexdigest() != spec['sha256']:
        raise ValueError('Не збігається SHA-256')


def archive_path(root, spec):
    if not re.fullmatch(r'wine-[0-9]+[.][0-9]+', spec['tag']):
        raise ValueError('Потрібна закріплена версія Wine')
    archive = root / (spec['tag'] + '.tar.xz')
    version = spec['tag'].removeprefix('wine-')
    if spec['url'] != f'https://dl.winehq.org/wine/source/{version}/{archive.name}':
        raise ValueError('Некоректний URL WineHQ')
    if archive.is_symlink() or root.is_symlink():
        raise ValueError('Символічні посилання заборонено')
    return archive


def verify(root, spec):
    archive = archive_path(root, spec)
    check_hash(archive, spec)
    if 'signature' in spec:
        verify_signature(archive, spec, REPO / 'verification/wine')
    return archive


def verify_signature(archive, spec, directory):
    signature = directory / spec['signature']
    key = directory / spec.get('key', 'wine-key.gpg')
    check_hash(signature, {'sha256': spec['signature_sha256']})
    check_hash(key, {'sha256': spec['key_sha256']})
    result = subprocess.run(['gpgv', '--keyring', str(key), '--status-fd', '1',
                             str(signature), str(archive)], check=True,
                            stdout=subprocess.PIPE, text=True)
    if not any(line.startswith(f"[GNUPG:] VALIDSIG {spec['fingerprint']} ")
               for line in result.stdout.splitlines()):
        raise ValueError('Не збігається відбиток ключа')


def fetch(root, spec):
    archive = archive_path(root, spec)
    if archive.exists():
        return verify(root, spec)
    with tempfile.TemporaryDirectory(dir=root) as temp:
        path = Path(temp) / archive.name
        with urllib.request.urlopen(spec['url'], timeout=60) as source, path.open('xb') as output:
            shutil.copyfileobj(source, output)
        check_hash(path, spec)
        path.replace(archive)
    return archive


# Файли i386 з обчисленнями, які в Rosetta повільні без SSE2.
SSE_OBJECTS = {
    'opengl32': ('thunks', 'wgl'),
    'dsound': ('buffer', 'dsound', 'dsound_convert', 'mixer', 'primary', 'sound3d'),
}


def configure_sse(makefile, spec):
    for library, names in SSE_OBJECTS.items():
        flags = spec.get(library + '_i386_flags')
        if not flags:
            continue
        if flags != ['-msse2', '-mfpmath=sse']:
            raise ValueError(f'Непідтримувані параметри {library}')
        targets = ' '.join(f'dlls/{library}/i386-windows/{name}.o' for name in names)
        with makefile.open('a') as output:
            print(f"\n{targets}: i386_CFLAGS += {' '.join(flags)}", file=output)


def check_sse_libraries(work, spec):
    """Порожній glob пропустив би відсутній файл у маніфесті."""
    for library in SSE_OBJECTS:
        path = work / f'dlls/{library}/i386-windows/{library}.dll'
        if spec.get(library + '_i386_flags') and not (path.is_file() and path.stat().st_size):
            raise FileNotFoundError(f'Збірка не створила {path}')


def build(root, spec, *, freetype=None, gnutls=None, patch_dir=REPO / 'patches/wine',
          archive_root=None, portable=False):
    uid = os.geteuid()
    if uid == 0 or uid != os.getuid() or 'SUDO_USER' in os.environ:
        raise PermissionError('Запустіть збірку без sudo та підвищення привілеїв')
    if root.is_symlink() or root.stat().st_uid != uid:
        raise PermissionError('Використайте власний робочий каталог')
    archive = verify(archive_root or root, spec)
    if gnutls is not None:
        gnutls = gnutls.resolve()
        tls_library = gnutls / 'lib/libgnutls.30.dylib'
        if not tls_library.is_file() or not (gnutls / 'include/gnutls/gnutls.h').is_file():
            raise FileNotFoundError(f'Відсутня бібліотека або заголовки GnuTLS у {gnutls}')
    if freetype is not None:
        freetype = freetype.resolve()
        library = freetype / 'lib/libfreetype.6.dylib'
        if not library.is_file() or not (freetype / 'include/freetype2/ft2build.h').is_file():
            raise FileNotFoundError(f'Відсутня бібліотека або заголовки FreeType у {freetype}')
    run = Path(tempfile.mkdtemp(prefix='wine-build-', dir=root))
    work = run / 'build'
    work.mkdir()
    env = {
        'HOME': str(run),
        'DEVELOPER_DIR': os.environ.get('DEVELOPER_DIR', '/Applications/Xcode.app/Contents/Developer'),
        'TMPDIR': str(run),
        'PATH': '/opt/homebrew/opt/bison/bin:/opt/homebrew/opt/mingw-w64/bin:/usr/bin:/bin',
        'CC': '/usr/bin/clang -arch x86_64',
        'CXX': '/usr/bin/clang++ -arch x86_64',
        'LC_ALL': 'C',
    }
    font_option = '--without-freetype'
    if freetype is not None:
        (run / 'freetype').symlink_to(freetype, target_is_directory=True)
        font_option = '--with-freetype'
        env['FREETYPE_CFLAGS'] = '-I../freetype/include/freetype2'
        env['FREETYPE_LIBS'] = (
            '-L../freetype/lib -lfreetype -Wl,-rpath,@loader_path/../../../freetype/lib'
        )
        # Wine завантажує FreeType через dlopen. Задайте повний шлях до локальної бібліотеки.
        env['ac_cv_lib_soname_freetype'] = str(library)
    configure = ['/usr/bin/arch', '-x86_64', '/bin/sh', f"../{spec['tag']}/configure",
                 '--enable-archs=i386,x86_64', '--without-x', font_option]
    if gnutls is not None:
        (run / 'gnutls').symlink_to(gnutls, target_is_directory=True)
        configure.append('--with-gnutls')
        env['GNUTLS_CFLAGS'] = '-I../gnutls/include'
        env['GNUTLS_LIBS'] = '-L../gnutls/lib -lgnutls'
        env['ac_cv_lib_soname_gnutls'] = str(tls_library)
    if portable:
        if not (gnutls and freetype):
            raise ValueError('Для переносимої збірки потрібні обидві бібліотеки')
        for name, path in [('gnutls', tls_library), ('freetype', library)]:
            env['ac_cv_lib_soname_' + name] = '@loader_path/' + path.name
        configure += ['--disable-tests', '--prefix=/usr/local']
        env.update(CFLAGS='-O2 -g0', CXXFLAGS='-O2 -g0')
    commands = [
        ['/usr/bin/tar', '-xf', str(archive.absolute()), '-C', '..'],
        configure,
        ['/usr/bin/arch', '-x86_64', '/usr/bin/make', '-j10' if portable else '-j4'],
    ]
    with (run / 'build.log').open('x') as log:
        print(f'Журнал: {log.name}', file=sys.stderr, flush=True)
        if freetype is not None:
            print(f'FreeType: {library}', file=log)
        for command in commands:
            if command == configure and 'patches' in spec:
                apply_series(run / spec['tag'], patch_dir, spec['patches'], env, log)
            print(json.dumps(command), file=log, flush=True)
            with subprocess.Popen(command, cwd=work, env=env, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True, errors='replace') as process:
                for line in process.stdout:
                    log.write(line)
                    print(line, end='', file=sys.stderr, flush=True)
                status = process.wait()
                if status:
                    raise subprocess.CalledProcessError(status, command)
            if command == configure:
                configure_sse(work / 'Makefile', spec)
            if command == configure and gnutls is not None:
                config = (work / 'include/config.h').read_text().splitlines()
                soname = env['ac_cv_lib_soname_gnutls']
                required = [f'SONAME_LIBGNUTLS "{soname}"', 'HAVE_GNUTLS_CIPHER_INIT 1']
                if portable:
                    required.append('SONAME_LIBFREETYPE "@loader_path/libfreetype.6.dylib"')
                for setting in required:
                    if f'#define {setting}' not in config:
                        raise ValueError(f'Wine configure не підтвердив {setting}')
    check_sse_libraries(work, spec)
    files = [work / 'loader/wine', work / 'server/wineserver',
             work / 'dlls/wow64cpu/x86_64-windows/wow64cpu.dll',
             *work.glob('dlls/opengl32/*-windows/opengl32.dll'),
             *work.glob('dlls/opengl32/opengl32.so'),
             *work.glob('dlls/dsound/i386-windows/dsound.dll'),
             *work.glob('dlls/kernelbase/*-windows/kernelbase.dll')]
    manifest = {
        'wine': spec, 'commands': commands,
        'libraries': {str(p): hashlib.sha256(p.read_bytes()).hexdigest()
                      for p in ([library] if freetype else []) + ([tls_library] if gnutls else [])},
        'artifacts': {str(p.relative_to(work)): hashlib.sha256(p.read_bytes()).hexdigest()
                      for p in files if p.is_file()},
    }
    (run / 'manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + '\n')
    return run


def main():
    actions = {'fetch': fetch, 'verify': verify, 'build': build}
    parser = argparse.ArgumentParser(description='Отримання, перевірка та збірка Wine')
    parser.add_argument('action', choices=actions)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--freetype', type=Path, help='Каталог встановленої FreeType x86_64')
    parser.add_argument('--gnutls', type=Path, help='Каталог встановленої GnuTLS x86_64')
    args = parser.parse_args()
    if (args.freetype or args.gnutls) and args.action != 'build':
        parser.error('--freetype та --gnutls доступні лише для build')
    repo = Path(__file__).resolve().parents[1]
    root = args.directory.absolute()
    if root.resolve().is_relative_to(repo):
        parser.error('Виберіть каталог поза репозиторієм')
    try:
        spec = json.loads((repo / 'sources.lock').read_text())['wine']
        if not spec.get('signature') or not spec.get('patches'):
            raise ValueError('У sources.lock немає підпису або серії патчів Wine')
        if args.action == 'build':
            print(build(root, spec, freetype=args.freetype, gnutls=args.gnutls))
        else:
            print(actions[args.action](root, spec))
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
