"""Створити локальний пакет CS Mac поза репозиторієм."""
import argparse
import hashlib
import json
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

if __package__:
    from . import install, wine
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import install
    import wine

ROOT = Path(__file__).resolve().parents[1]
VERSION = '1.1.5'
TITLE = 'CS-Mac-' + VERSION
LOCK = json.loads((ROOT / 'sources.lock').read_text())
TOOLS = {spec['archive']: (spec['license'], spec['sha256']) for spec in LOCK['release_verifier']}


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def hashes(root):
    return {p.relative_to(root).as_posix(): sha(p) for p in sorted(root.rglob('*')) if p.is_file()}


def check_tree(root):
    denied = {'drive_c', 'dosdevices', 'steamapps', 'steam.exe', 'steamsetup.exe', 'userdata',
              'loginusers.vdf', 'config.vdf', 'user.reg', 'system.reg', 'hl.exe', '.git', '.ds_store'}
    for path in root.rglob('*'):
        if path.name.lower() in denied or path.name.lower().startswith('ssfn'):
            raise ValueError(f'Зайвий файл у пакеті: {path}')
        if path.is_symlink() and (path.readlink().is_absolute() or not path.resolve().is_relative_to(root.resolve())
                                  or not path.is_file()):
            raise ValueError(f'Стороннє посилання у пакеті: {path}')
        if path.is_file() and not path.is_symlink():
            data = path.read_bytes()
            if any(x in data for x in (b'/Users/', b'/private/tmp/', b'/opt/homebrew/')):
                raise ValueError(f'Локальний шлях у файлі {path}')


def run(*cmd, **kwargs):
    subprocess.run(list(map(str, cmd)), check=True, **kwargs)


def output(*cmd):
    return subprocess.check_output(list(map(str, cmd)), text=True).strip()


def link_target(name, libs):
    if name.startswith(('/usr/lib/', '/System/Library/', '@loader_path/', '@rpath/')):
        return name
    if Path(name).name in libs:
        return '@loader_path/' + Path(name).name
    raise ValueError(f'Непереносима бібліотека {name}')


def linked(path):
    return [line.strip().split(' (compatibility')[0] for line in output('otool', '-L', path).splitlines()[1:]]


def sign(path):
    run('codesign', '--force', '--sign', '-', '--timestamp=none', path)


def portable_tls(build, dest, log_path):
    version = next(dep['version'] for dep in LOCK['tls']['packages'] if dep['name'] == 'gnutls')
    source = (build / 'gnutls').resolve().parent / ('gnutls-' + version)
    with tempfile.TemporaryDirectory(dir=build) as temp:
        copy = Path(temp) / 'source'
        shutil.copytree(source, copy, symlinks=True)
        with log_path.open('w') as log:
            run(*install.ARCH, '/usr/bin/make', '-j4', '-W', 'priority.c', '-W', 'global.c',
                'system_config_file=/etc/gnutls/config', 'libgnutls.la', cwd=copy / 'lib',
                stdout=log, stderr=subprocess.STDOUT)
        shutil.copyfile(copy / 'lib/.libs/libgnutls.30.dylib', dest)


def libraries(build, unix, log_path):
    names = {name: build / 'gnutls/lib' / name for name in LOCK['tls']['reference_library_sha256']}
    names['libfreetype.6.dylib'] = build / 'freetype/lib/libfreetype.6.dylib'
    for name, source in names.items():
        dest = unix / name
        if name == 'libgnutls.30.dylib':
            portable_tls(build, dest, log_path)
        else:
            shutil.copyfile(source, dest)
        dest.chmod(0o755)
        args = ['-id', '@loader_path/' + name]
        for old in linked(dest)[1:]:
            new = link_target(old, names)
            if new != old:
                args.extend(['-change', old, new])
        run('install_name_tool', *args, dest)
        run('strip', '-S', '-x', dest)


def native(path, arch):
    run('lipo', '-verify_arch', arch, path)
    for dep in linked(path):
        link_target(dep, set())
        if dep.startswith(('@loader_path/', '@rpath/')) and not (path.parent / Path(dep).name).is_file():
            raise ValueError(f'Бракує {dep} для {path.name}')
    sign(path)


def graphics_sources():
    group = LOCK['cs2']
    result = {}
    for entry in [group['dxmt'], *group['inputs']]:
        result[entry['name']] = install.verify_dependency_archive(entry)
    install.patches.verified_series(ROOT / 'patches/dxmt', group['dxmt']['patches'])
    return result


def prepare_graphics(root):
    sources = graphics_sources()
    work = root / 'graphics'
    work.mkdir()
    for name, archive in sources.items():
        run('/usr/bin/tar', '-xf', archive, cwd=work)
    headers = work / 'dxmt/include/native/directx'
    if headers.exists():
        headers.rmdir()
    (work / 'directx').rename(headers)
    with (work / 'patch.log').open('x') as log:
        install.patches.apply_series(work / 'dxmt', ROOT / 'patches/dxmt',
                                     LOCK['cs2']['dxmt']['patches'], os.environ.copy(), log)
    run('/bin/sh', ROOT / 'scripts/cs2/build-tools.sh', cwd=work)


def build_graphics(root, build):
    work = root / 'graphics'
    stage_dir = work / 'stage'
    template = work / 'dxmt/version.h.in'
    template.write_text(template.read_text().replace('@VCS_TAG@', LOCK['cs2']['dxmt']['tag']))
    env = dict(os.environ, PATH=os.pathsep.join([str(ROOT / 'scripts/cs2/tools'),
               str(work / 'ninja-build'), os.environ['PATH']]),
               TOOLCHAINS='com.apple.dt.toolchain.Metal.32023.925.10')
    env.pop('CS_MAC_XCRUN', None)
    meson = [sys.executable, 'meson/meson.py']
    run(*meson, 'setup', 'dx64', 'dxmt', '--cross-file', ROOT / 'scripts/cs2/win64.ini',
        '-Dnative_llvm_path=' + str(work / 'llvm15-port'), '-Dwine_build_path=' + str(build / 'build'),
        "-Dcpp_link_args=['-pthread']", '--buildtype', 'release', '--prefix', stage_dir, cwd=work, env=env)
    run(work / 'ninja-build/ninja', '-C', 'dx64', '-j6', cwd=work, env=env)
    run(*meson, 'install', '--no-rebuild', '-C', 'dx64', cwd=work, env=env)
    write(work / 'graphics.json', {'sources': LOCK['cs2'], 'files': hashes(stage_dir)})


def verify_graphics(work):
    manifest = json.loads((work / 'graphics.json').read_text())
    stage_dir = work / 'stage'
    if manifest['sources'] != LOCK['cs2'] or hashes(stage_dir) != manifest['files']:
        raise ValueError('Перевірка збірки DXMT не пройшла')
    return stage_dir


def stage_graphics(stage_dir, runtime):
    dest = runtime / 'lib/wine'
    for name in ['winemetal', 'd3d10core', 'dxgi', 'd3d11']:
        source = stage_dir / 'x86_64-windows' / (name + '.dll')
        target = dest / 'x86_64-windows' / source.name
        shutil.copyfile(source, target)
        run('x86_64-w64-mingw32-strip', '--strip-debug', target)
        for file in [source, target]:
            with file.open('rb') as binary:
                binary.seek(64)
                if binary.read(16) != b'Wine builtin DLL':
                    raise ValueError(f'Відсутня позначка Wine у {file.name}')
    metal = dest / 'x86_64-unix/winemetal.so'
    shutil.copyfile(stage_dir / 'x86_64-unix/winemetal.so', metal)
    run('/usr/bin/strip', '-x', metal)


def stage(build, dest):
    manifest = json.loads((build / 'manifest.json').read_text())
    if manifest['wine'] != unified_spec():
        raise ValueError('Інша версія Wine або серія патчів')
    config = (build / 'build/include/config.h').read_text()
    for name, lib in [('FREETYPE', 'libfreetype.6.dylib'), ('GNUTLS', 'libgnutls.30.dylib')]:
        if f'#define SONAME_LIB{name} "@loader_path/{lib}"' not in config:
            raise ValueError(f'Потрібна переносима збірка Wine з {lib}')
    for rel, expected in manifest['artifacts'].items():
        wine.check_hash(build / 'build' / rel, {'sha256': expected})
    for path, expected in manifest['libraries'].items():
        wine.check_hash(Path(path), {'sha256': expected})
    with tempfile.TemporaryDirectory(dir=build) as temp:
        env = dict(os.environ, PATH='/opt/homebrew/opt/bison/bin:/opt/homebrew/opt/mingw-w64/bin:/usr/bin:/bin')
        with (dest.parent / 'install.log').open('w') as log:
            run(*install.ARCH, '/usr/bin/make', 'install-lib', 'INSTALL_PROGRAM_FLAGS=-s', 'STRIP=strip -x',
                'DESTDIR=' + temp, cwd=build / 'build', env=env, stdout=log, stderr=subprocess.STDOUT)
        shutil.copytree(Path(temp) / 'usr/local', dest, symlinks=True)
    unix = dest / 'lib/wine/x86_64-unix'
    libraries(build, unix, dest.parent / 'tls.log')
    stage_graphics(verify_graphics(build.parent / 'graphics'), dest)
    check_tree(dest)
    for path in [dest / 'bin/wine', dest / 'bin/wineserver', *sorted(unix.iterdir())]:
        native(path, 'x86_64')
    if output(dest / 'bin/wine', '--version') != 'wine-11.0':
        raise ValueError('Неочікувана версія Wine')


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + '\n')


def bundle(build, tools, out):
    image = out / 'image'
    app = image / 'CS Mac.app'
    contents = app / 'Contents'
    resources = contents / 'Resources'
    resources.mkdir(parents=True)
    binary = contents / 'MacOS/CSMac'
    binary.parent.mkdir()
    with (contents / 'Info.plist').open('wb') as info:
        plistlib.dump(dict(CFBundleName='CS Mac', CFBundleIdentifier='local.csmac.launcher',
                            CFBundleExecutable=binary.name, CFBundlePackageType='APPL',
                            CFBundleShortVersionString=VERSION, CFBundleVersion='15',
                            LSMinimumSystemVersion='27.2', NSHighResolutionCapable=True), info)
    run('/usr/bin/swiftc', '-O', '-parse-as-library', '-module-cache-path', out / 'modules',
        *sorted((ROOT / 'launcher/Sources/CSMac').glob('*.swift')), '-o', binary)
    stage(build, out / 'runtime')
    (out / 'runtime').rename(resources / 'runtime')
    verifier = resources / 'osslsigncode'
    shutil.copyfile(tools / 'verifier/build/osslsigncode', verifier)
    verifier.chmod(0o755)
    native(verifier, 'arm64')
    run('x86_64-w64-mingw32-gcc', '-Wall', '-Werror', '-municode', '-mwindows', '-O2', '-s',
        '-Wl,--no-insert-timestamp', ROOT / 'launcher/bridge/steam.c', '-o', resources / 'steam-bridge.exe')
    write(resources / 'steam.json', LOCK['steam_installer'])
    write(resources / 'runtime.json', hashes(resources))
    shutil.copytree(ROOT / 'licenses', resources / 'licenses')
    for src, dst in [(ROOT / 'LICENSE', 'LICENSE'),
                     (tools / 'verifier/osslsigncode-2.16/COPYING.txt', 'licenses/osslsigncode-GPL.txt'),
                     (tools / 'verifier/osslsigncode-2.16/LICENSE.txt', 'licenses/osslsigncode.txt'),
                     (tools / 'verifier/openssl-4.1.0/LICENSE.txt', 'licenses/openssl.txt')]:
        shutil.copyfile(src, resources / dst)
    check_tree(app)
    sign(app)
    run('codesign', '--verify', '--deep', '--strict', app)
    (image / 'Applications').symlink_to('/Applications')
    return app


def sbom():
    components = []

    def add(name, version, license_id, digest):
        components.append({'type': 'library', 'name': name, 'version': version,
                           'hashes': [{'alg': 'SHA-256', 'content': digest}],
                           'licenses': [{'expression': license_id}]})

    for name in ('wine', 'freetype'):
        spec = LOCK[name]
        add('Wine' if name == 'wine' else 'FreeType',
            spec.get('version') or spec['tag'].removeprefix('wine-'), spec['license'], spec['sha256'])
    for spec in LOCK['tls']['packages']:
        add(spec['name'], spec['version'], spec['library_license'], spec['sha256'])
    for filename, (license_id, digest) in TOOLS.items():
        name, version = filename.removesuffix('.tar.gz').split('-')
        add(name, version, license_id, digest)
    for item in [LOCK['cs2']['dxmt'], *LOCK['cs2']['inputs']]:
        add(item['name'], item.get('tag', item.get('ref')), item['license'], item['sha256'])
    return {'bomFormat': 'CycloneDX', 'specVersion': '1.5', 'version': 1,
            'metadata': {'component': {'type': 'application', 'name': 'CS Mac', 'version': VERSION}},
            'components': components}


def checksums(folder):
    lines = [sha(path) + '  ' + path.name + '\n' for path in sorted(folder.iterdir())
             if path.is_file() and path.name != 'SHA256SUMS']
    (folder / 'SHA256SUMS').write_text(''.join(lines))


def unified_spec():
    base = LOCK['wine']
    extra = LOCK['cs2']['wine']
    if extra['base'] != base['patches'][-1]['commit']:
        raise ValueError('Неправильна база патча DXMT')
    more = LOCK['extra']
    if more['base'] != extra['patches'][-1]['commit']:
        raise ValueError('Wrong base for patches/wine/extra')
    return dict(base, patches=base['patches'] + extra['patches'] + more['patches'])


def unified_wine(directory):
    spec = unified_spec()
    directory.mkdir()
    source = ROOT / 'patches/wine'
    for folder, entries in [(source, LOCK['wine']['patches']),
                            (source / 'cs2', LOCK['cs2']['wine']['patches']),
                            (source / 'extra', LOCK['extra']['patches'])]:
        for name, data in install.patches.verified_series(folder, entries):
            (directory / name).write_bytes(data)
    (directory / 'series').write_text(''.join(p['file'] + '\n' for p in spec['patches']))
    return spec


def prepare(root):
    install.preflight(False)
    deps = root / 'deps'
    deps.mkdir()
    ft, tls = install.build_deps(deps, LOCK)
    series = root / 'series'
    build = wine.build(root, unified_wine(series), freetype=ft, gnutls=tls, portable=True,
                       archive_root=ROOT / 'sources', patch_dir=series)
    print('Wine:', build, flush=True)
    prepare_graphics(root)
    build_graphics(root, build)
    (root / 'tools').mkdir(exist_ok=True)
    run('/bin/sh', ROOT / 'scripts/build-verifier.sh', root / 'tools')


def package(root):
    build, = root.glob('wine-build-*')
    tools = root / 'tools'
    for name, (_, expected) in TOOLS.items():
        wine.check_hash(tools / name, {'sha256': expected})
    if output('git', '-C', ROOT, 'status', '--porcelain', '--untracked-files=all'):
        raise ValueError('Для маніфесту потрібна чиста робоча копія Git')
    commit = output('git', '-C', ROOT, 'rev-parse', 'HEAD')
    out = Path(tempfile.mkdtemp(prefix='package-', dir=root))
    print('Пакет:', out, flush=True)
    app = bundle(build, tools, out)
    dist = out / 'dist'
    dist.mkdir()
    write(dist / 'sbom.cdx.json', sbom())
    write(dist / 'manifest.json', {
        'version': VERSION, 'commit': commit, 'signing': 'ad-hoc', 'notarized': False,
        'system': output('sw_vers', '-productVersion'), 'sdk': output('xcrun', '--sdk', 'macosx', '--show-sdk-version'),
        'swift': output('swiftc', '--version'), 'xcode': output('xcodebuild', '-version'),
        'clang': output('clang', '--version').splitlines()[0],
        'targets': ['arm64', 'x86_64', 'i386-windows', 'x86_64-windows'],
        'wine': unified_spec(), 'cs2': LOCK['cs2'], 'sources.lock': sha(ROOT / 'sources.lock'), 'files': hashes(app)
    })
    run('git', '-C', ROOT, 'archive', '--format=tar.gz', '--prefix=cs-run-in-mac/',
        '-o', dist / (TITLE + '-source.tar.gz'), commit, 'launcher', 'scripts', 'config', 'tests',
        'sources', 'verification', 'patches', 'licenses', 'LICENSE', 'sources.lock', 'README.md',
        'install.sh', 'docs', '.agents/skills/plan-loop', '.agents/skills/cs2-mac-research')
    for name in TOOLS:
        shutil.copyfile(tools / name, dist / name)
    checksums(dist)
    return out


def verify_files(app, manifest):
    check_tree(app)
    if hashes(app) != manifest['files']:
        raise ValueError('Файли пакета змінилися')


def image(out):
    app = out / 'image/CS Mac.app'
    dist = out / 'dist'
    manifest = json.loads((dist / 'manifest.json').read_text())
    verify_files(app, manifest)
    folder = app.parent
    if (set(folder.iterdir()) != {app, folder / 'Applications'}
            or (folder / 'Applications').readlink() != Path('/Applications')):
        raise ValueError('Неочікуваний вміст образу')
    run('codesign', '--verify', '--deep', '--strict', app)
    target = dist / (TITLE + '.dmg')
    run('hdiutil', 'create', '-fs', 'HFS+', '-format', 'UDZO', '-volname', 'CS Mac',
        '-srcfolder', folder, target)
    run('hdiutil', 'verify', target)
    with tempfile.TemporaryDirectory() as mount:
        run('hdiutil', 'attach', '-readonly', '-nobrowse', '-mountpoint', mount, target)
        try:
            mounted = Path(mount) / 'CS Mac.app'
            verify_files(mounted, manifest)
            run('codesign', '--verify', '--deep', '--strict', mounted)
        finally:
            run('hdiutil', 'detach', mount)
    checksums(dist)
    run('shasum', '-a', '256', '-c', 'SHA256SUMS', cwd=dist)
    print(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['build', 'package', 'image'])
    parser.add_argument('work', type=Path)
    args = parser.parse_args()
    if not os.getuid() or os.getuid() != os.geteuid() or 'SUDO_USER' in os.environ:
        raise PermissionError('Виконайте без sudo')
    root = args.work.resolve()
    if (root.is_relative_to(ROOT) or root.stat().st_uid != os.getuid()
            or root.stat().st_mode & 0o022 or any(c.isspace() for c in str(root))):
        raise ValueError('Потрібен власний каталог поза Git без пробілів і без стороннього запису')
    os.environ.setdefault('DEVELOPER_DIR', '/Applications/Xcode.app/Contents/Developer')
    if args.action == 'image':
        image(root)
    else:
        install.verify_sources(LOCK)
        graphics_sources()
        if args.action == 'build':
            prepare(root)
        else:
            package(root)


if __name__ == '__main__':
    main()
