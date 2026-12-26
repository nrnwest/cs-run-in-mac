"""Локальна збірка залежностей, Wine та встановлення Windows Steam."""
import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

if __package__:
    from . import patches, wine
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import patches
    import wine

ROOT = Path(__file__).resolve().parents[1]
ARCH = ['/usr/bin/arch', '-x86_64']
SYSTEM = '/usr/bin:/bin:/usr/sbin:/sbin'


def verify_dependency(spec):
    archive = ROOT / spec['archive']
    if archive.is_symlink() or not archive.resolve().is_relative_to(ROOT / 'sources'):
        raise ValueError(f'Некоректний шлях до архіву {archive.name}')
    wine.check_hash(archive, spec)
    wine.verify_signature(archive, spec, ROOT / 'verification/deps')
    return archive


def verify_sources(lock):
    spec = lock['wine']
    if not spec.get('signature') or not spec.get('patches'):
        raise ValueError('Відсутній підпис або серія патчів Wine')
    archive = wine.verify(ROOT / 'sources', spec)
    if archive != ROOT / spec['archive']:
        raise ValueError('Некоректний шлях до Wine')
    print('OK', archive.name, flush=True)
    for dep in [lock['freetype'], *lock['tls']['packages']]:
        print('OK', verify_dependency(dep).name, flush=True)
    for name, _ in patches.verified_series(ROOT / 'patches/wine', spec['patches']):
        print('OK', name, flush=True)
    extra = lock['cs2']
    if extra['wine']['base'] != spec['patches'][-1]['commit']:
        raise ValueError('Неправильна база патча DXMT')
    patches.verified_series(ROOT / 'patches/wine/cs2', extra['wine']['patches'])
    patches.verified_series(ROOT / 'patches/wine/extra', lock['extra']['patches'])
    patches.verified_series(ROOT / 'patches/dxmt', extra['dxmt']['patches'])
    for entry in [extra['dxmt'], *extra['inputs']]:
        print('OK', verify_dependency_archive(entry).name, flush=True)


def verify_dependency_archive(entry):
    archive = ROOT / entry['archive']
    if archive.is_symlink() or archive.resolve().parent != ROOT / 'sources/dxmt':
        raise ValueError('Некоректний шлях до архіву DXMT')
    wine.check_hash(archive, entry)
    return archive


def preflight(steam):
    if platform.system() != 'Darwin' or platform.machine() != 'arm64':
        raise ValueError('Потрібні macOS Apple Silicon і нативний Python 3')
    tools = ['cmake', 'pkg-config', 'gpgv', 'git', 'make', 'clang', 'swiftc',
             'i686-w64-mingw32-gcc', 'x86_64-w64-mingw32-gcc']
    if steam:
        tools += ['osslsigncode', 'curl']
    missing = [t for t in tools if not shutil.which(t)]
    if missing:
        raise ValueError('Встановіть інструменти за README: ' + ', '.join(missing))
    developer = os.environ.get('DEVELOPER_DIR', '/Applications/Xcode.app/Contents/Developer')
    if not (Path(developer) / 'usr/bin/xcodebuild').is_file():
        raise ValueError('Укажіть DEVELOPER_DIR повної інсталяції Xcode')
    if not Path('/opt/homebrew/opt/bison/bin/bison').is_file():
        raise ValueError('Потрібен Homebrew bison')
    subprocess.run(ARCH + ['/usr/bin/true'], check=True)
    subprocess.run(ARCH + ['/usr/bin/clang', '--version'], check=True,
                   env=dict(os.environ, DEVELOPER_DIR=developer))
    if steam and not Path('/opt/homebrew/etc/ca-certificates/cert.pem').is_file():
        raise ValueError('Потрібен пакет ca-certificates')


def build_deps(work, lock):
    ft = work / 'freetype'
    tls = work / 'tls'
    env = dict(PATH=SYSTEM, LC_ALL='C', HOME=str(work), TMPDIR=str(work),
               DEVELOPER_DIR=os.environ.get('DEVELOPER_DIR', '/Applications/Xcode.app/Contents/Developer'))
    log = work / 'dependencies.log'

    def run(cmd, cwd=work):
        print(' '.join(map(str, cmd)), flush=True)
        with log.open('a') as out:
            print(' '.join(map(str, cmd)), file=out, flush=True)
            subprocess.run(cmd, check=True, cwd=cwd, env=env, stdout=out, stderr=subprocess.STDOUT)

    print('Журнал залежностей:', log, flush=True)
    spec = lock['freetype']
    run(['/usr/bin/tar', '-xf', ROOT / spec['archive']])
    cmake = shutil.which('cmake')
    run([cmake, '-S', 'freetype-' + spec['version'], '-B', 'ft-build',
         *spec['build_flags'], '-DCMAKE_INSTALL_PREFIX=' + str(ft)])
    run([cmake, '--build', 'ft-build', '--parallel', '6'])
    run([cmake, '--install', 'ft-build'])
    env.update(CC='/usr/bin/clang -arch x86_64', CXX='/usr/bin/clang++ -arch x86_64',
               CFLAGS='-O2 -arch x86_64', CPPFLAGS=f'-I{tls}/include', LDFLAGS=f'-L{tls}/lib',
               PKG_CONFIG=shutil.which('pkg-config'), PKG_CONFIG_LIBDIR=f'{tls}/lib/pkgconfig',
               lt_cv_sys_max_cmd_len='131072')
    for spec in lock['tls']['packages']:
        source = work / (spec['name'] + '-' + spec['version'])
        run(['/usr/bin/tar', '-xf', ROOT / spec['archive']])
        run(ARCH + ['/bin/sh', './configure', '--prefix=' + str(tls), *spec['build_flags']], source)
        run(ARCH + ['/usr/bin/make', '-j6'], source)
        run(ARCH + ['/usr/bin/make', 'install'], source)
    libraries = [ft / 'lib/libfreetype.6.dylib']
    libraries.extend(tls / 'lib' / name for name in lock['tls']['reference_library_sha256'])
    for lib in libraries:
        run(['/usr/bin/lipo', '-verify_arch', 'x86_64', lib])
    return ft, tls


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--verify', action='store_true', help='Перевірити локальні джерела')
    modes.add_argument('--deps-only', action='store_true', help='Зібрати лише залежності')
    modes.add_argument('--build-only', action='store_true', help='Зібрати Wine без Steam')
    parser.add_argument('--unified', action='store_true', help='Зібрати Wine з DXMT для трьох ігор')
    args = parser.parse_args()
    if not os.getuid() or os.getuid() != os.geteuid() or 'SUDO_USER' in os.environ:
        raise PermissionError('Виконайте без sudo')
    lock = json.loads((ROOT / 'sources.lock').read_text())
    verify_sources(lock)
    if args.verify:
        return
    preflight(not (args.deps_only or args.build_only))
    if not (args.deps_only or args.build_only):
        check_shortcuts()
    home = Path.home()
    base = home / '.cs-run-in-mac'
    if args.unified:
        base = home / '.cs-run-in-mac-unified'
        os.environ.setdefault('DEVELOPER_DIR', '/Applications/Xcode.app/Contents/Developer')
    if any(c.isspace() for c in str(base)):
        raise ValueError('Для бібліотек Wine потрібен домашній шлях без пробілів')
    if base.resolve().is_relative_to(ROOT) or base.is_symlink():
        raise ValueError('Потрібен окремий каталог поза Git')
    base.mkdir(mode=0o700, exist_ok=True)
    if base.stat().st_uid != os.getuid() or base.stat().st_mode & 0o022:
        raise PermissionError('Перевірте права на ' + str(base))
    install(base, lock, args)


def limit_drives(prefix):
    drives = prefix / 'dosdevices'
    disk = prefix / 'drive_c'
    users = disk / 'users'
    for folder in (prefix, drives, disk, users):
        if folder.is_symlink() or not folder.is_dir():
            raise ValueError(f'Некоректний каталог Wine {folder}')
    if (drives / 'c:').resolve(strict=True) != disk.resolve():
        raise ValueError('Некоректний диск C:')
    for link in drives.iterdir():
        if link.name == 'c:':
            continue
        if not link.is_symlink():
            raise ValueError(f'Невідома прив’язка {link}')
        link.unlink()
    for profile in users.iterdir():
        if profile.is_symlink():
            raise ValueError(f'Невідомий профіль {profile}')
        if profile.is_dir():
            for link in profile.iterdir():
                if link.is_symlink() and not link.resolve().is_relative_to(disk.resolve()):
                    link.unlink()
                    link.mkdir(mode=0o700)


def verify_steam(path, spec):
    wine.check_hash(path, spec)
    result = subprocess.run(['osslsigncode', 'verify', '-CAfile',
                             '/opt/homebrew/etc/ca-certificates/cert.pem', '-in', str(path)],
                            check=True, text=True, stdout=subprocess.PIPE)
    if not any(line.strip().startswith(f"Subject: CN={spec['signer']},")
               for line in result.stdout.splitlines()):
        raise ValueError('Підпис видавця Steam не збігається')


def check_shortcuts():
    for folder in ('Applications', 'Desktop'):
        path = Path.home() / folder / 'Steam Wine.app'
        if path.exists() or path.is_symlink():
            raise FileExistsError(f'Шлях уже зайнятий: {path}')


def setup_steam(base, binary, spec, *, unified=False):
    check_shortcuts()
    prefix = base / 'prefix'
    disk = prefix / 'drive_c'
    steam = disk / 'Program Files (x86)/Steam/steam.exe'
    env = dict(os.environ, WINEPREFIX=str(prefix), WINE_CS_STEAM_GPU='1', WINEDEBUG='-all',
               WINEDLLOVERRIDES='mscoree,mshtml,gameoverlayrenderer=')
    env.pop('WINE_CS_FRAMES', None)
    if prefix.is_symlink() or disk.is_symlink():
        raise ValueError('Некоректний префікс Wine')
    if not steam.is_file():
        with tempfile.TemporaryDirectory(dir=base) as tmp:
            setup = Path(tmp) / 'SteamSetup.exe'
            subprocess.run(['/usr/bin/curl', '-q', '-fSL', '--proto', '=https',
                            '--proto-redir', '=https', '-o', str(setup), spec['url']], check=True)
            verify_steam(setup, spec)
            subprocess.run([str(binary), 'wineboot', '-i'], env=env, check=True, cwd=base)
            limit_drives(prefix)
            with tempfile.TemporaryDirectory(dir=disk) as stage:
                target = Path(stage) / setup.name
                shutil.copyfile(setup, target)
                wine.check_hash(target, spec)
                print('Залиште типовий шлях Steam. Зніміть прапорець запуску Steam наприкінці.', flush=True)
                subprocess.run([str(binary), 'start', '/wait', 'C:\\' + target.parent.name + '\\' + setup.name],
                               env=env, cwd=disk, check=True)
        if not steam.is_file():
            raise ValueError('Steam не встановлено за типовим шляхом')
    subprocess.run(['/bin/sh', str(ROOT / 'scripts/install-steam-app.sh'),
                    str(binary), str(prefix), *(['--unified'] if unified else [])], check=True)


def install(base, lock, args):
    unified = getattr(args, 'unified', False)
    if unified:
        if __package__:
            from . import release
        else:
            import release
    digest = hashlib.sha256(json.dumps(lock, sort_keys=True).encode())
    for name in ('wine.py', 'patches.py', 'install.py'):
        digest.update((ROOT / 'scripts' / name).read_bytes())
    if unified:
        for name in ('release.py', 'cs2/build-tools.sh', 'cs2/win64.ini', 'cs2/tools/xcrun'):
            digest.update((ROOT / 'scripts' / name).read_bytes())
    stamp = digest.hexdigest()

    def cached(link):
        if not link.exists() and not link.is_symlink():
            return False
        if (not link.is_symlink() or not link.resolve().is_relative_to(base.resolve())
                or (link / 'recipe.sha256').read_text() != stamp):
            raise ValueError(f'Перевірте наявну збірку {link}. Збережіть її перед оновленням.')
        return True

    deps = base / 'dependencies'
    if not cached(deps):
        work = Path(tempfile.mkdtemp(prefix='build-', dir=base))
        build_deps(work, lock)
        (work / 'recipe.sha256').write_text(stamp)
        deps.symlink_to(work.name)
    if args.deps_only:
        return
    current = base / 'current'
    needs_build = not cached(current)
    if needs_build and unified:
        work = Path(tempfile.mkdtemp(prefix='unified-', dir=base))
        series = work / 'series'
        run = wine.build(work, release.unified_wine(series), freetype=deps / 'freetype',
                         gnutls=deps / 'tls', archive_root=ROOT / 'sources', portable=True,
                         patch_dir=series)
        release.prepare_graphics(work)
        release.build_graphics(work, run)
        release.stage(run, work / 'runtime')
        (work / 'recipe.sha256').write_text(stamp)
        current.symlink_to(work.name)
    elif needs_build:
        run = wine.build(base, lock['wine'], freetype=deps / 'freetype',
                         gnutls=deps / 'tls', archive_root=ROOT / 'sources')
        if not os.access(run / 'build/wine', os.X_OK):
            raise ValueError('Відсутній виконуваний файл Wine')
        (run / 'recipe.sha256').write_text(stamp)
        current.symlink_to(run.name)
    binary = current.resolve() / ('runtime/bin/wine' if unified else 'build/wine')
    if not os.access(binary, os.X_OK):
        raise ValueError(f'Перевірте {binary}')
    print('Wine:', binary, flush=True)
    if not args.build_only:
        setup_steam(base, binary, lock['steam_installer'], unified=unified)


if __name__ == '__main__':
    try:
        main()
    except (OSError, KeyError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f'Помилка: {error}')
