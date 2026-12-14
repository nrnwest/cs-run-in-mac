import hashlib
import io
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import wine


class WineTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='wine test ')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.archive = self.root / 'wine-11.0.tar.xz'
        self.archive.write_bytes(b'fixture')
        self.spec = {
            'tag': 'wine-11.0',
            'url': 'https://dl.winehq.org/wine/source/11.0/wine-11.0.tar.xz',
            'sha256': hashlib.sha256(b'fixture').hexdigest(),
        }

    def test_verify_path_with_spaces(self):
        self.assertEqual(wine.verify(self.root, self.spec), self.archive)

    def test_missing_source(self):
        self.archive.unlink()
        with self.assertRaises(FileNotFoundError):
            wine.verify(self.root, self.spec)

    def test_wrong_hash(self):
        self.archive.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            wine.verify(self.root, self.spec)

    def test_require_pinned_release(self):
        for tag in ('latest', '../wine-11.0', 'wine-11.0-rc'):
            with self.subTest(tag=tag), self.assertRaisesRegex(ValueError, 'версія'):
                wine.verify(self.root, self.spec | {'tag': tag})

    def test_fetch_once(self):
        self.archive.unlink()
        with patch('urllib.request.urlopen', return_value=io.BytesIO(b'fixture')) as download:
            wine.fetch(self.root, self.spec)
            wine.fetch(self.root, self.spec)
        self.assertEqual(self.archive.read_bytes(), b'fixture')
        self.assertEqual(download.call_count, 1)

    def test_reject_bad_download(self):
        self.archive.unlink()
        with patch('urllib.request.urlopen', return_value=io.BytesIO(b'bad')):
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                wine.fetch(self.root, self.spec)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_refuse_symlink(self):
        with tempfile.TemporaryDirectory() as outside:
            target = Path(outside) / 'other'
            target.write_bytes(b'fixture')
            self.archive.unlink()
            self.archive.symlink_to(target)
            with self.assertRaisesRegex(ValueError, 'посилання'):
                wine.fetch(self.root, self.spec)
            self.assertEqual(target.read_bytes(), b'fixture')

    def test_reject_foreign_url(self):
        self.archive.unlink()
        with patch('urllib.request.urlopen') as download:
            with self.assertRaisesRegex(ValueError, 'URL'):
                wine.fetch(self.root, self.spec | {'url': 'file:///tmp/test'})
            download.assert_not_called()

    @patch('pwd.getpwuid')
    @patch('os.getgroups', return_value=[20, 80])
    def test_build_rejects_other_admin(self, groups, user):
        user.return_value.pw_name = 'other'
        with patch('os.geteuid', return_value=65533), patch('os.getuid', return_value=65533), self.assertRaises(PermissionError):
            wine.build(self.root, self.spec)
        self.assertEqual(list(self.root.iterdir()), [self.archive])

    @patch('pwd.getpwuid')
    @patch('os.getgroups', return_value=[20, 80])
    def test_primary_account(self, groups, user):
        user.return_value.pw_name = 'localuser'
        self.fixture('touch success')
        run = wine.build(self.root, self.spec)
        self.assertTrue((run / 'build/success').is_file())

    @patch('pwd.getpwuid')
    @patch('os.getgroups', return_value=[20])
    def test_reject_elevated_build(self, groups, user):
        user.return_value.pw_name = 'standarduser'
        with patch.dict(os.environ, SUDO_USER='localuser'):
            with self.assertRaises(PermissionError):
                wine.build(self.root, self.spec)
        with patch('os.geteuid', return_value=0):
            with self.assertRaises(PermissionError):
                wine.build(self.root, self.spec)
        self.assertEqual(list(self.root.iterdir()), [self.archive])

    def fixture(self, recipe, configure=''):
        script = f"""#!/bin/sh
{configure}
printf 'all:\\n\\t{recipe}\\n' > Makefile
"""
        data = script.encode()
        entry = tarfile.TarInfo('wine-11.0/configure')
        entry.mode = 0o755
        entry.size = len(data)
        with tarfile.open(self.archive, 'w:xz') as tar:
            tar.addfile(entry, io.BytesIO(data))
        self.spec['sha256'] = hashlib.sha256(self.archive.read_bytes()).hexdigest()

    @patch('pwd.getpwuid')
    @patch('os.getgroups', return_value=[20])
    def test_build_failure(self, groups, user):
        user.return_value.pw_name = 'standarduser'
        self.fixture('echo compile-error && exit 2')
        with self.assertRaises(subprocess.CalledProcessError):
            wine.build(self.root, self.spec)
        log, = self.root.glob('*/build.log')
        self.assertIn('compile-error', log.read_text())

    @patch('pwd.getpwuid')
    @patch('os.getgroups', return_value=[20])
    def test_clean_builds(self, groups, user):
        user.return_value.pw_name = 'standarduser'
        self.fixture('touch success')
        first = wine.build(self.root, self.spec)
        second = wine.build(self.root, self.spec)
        self.assertNotEqual(first, second)
        for directory in (first, second):
            self.assertEqual(directory.parent, self.root)
            self.assertTrue((directory / 'build/success').is_file())

    def test_cli_verify_uses_lock(self):
        result = subprocess.run(
            [sys.executable, wine.__file__, 'verify', str(self.root)],
            text=True, capture_output=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('SHA-256', result.stderr)

    def test_cli_rejects_repo_output(self):
        result = subprocess.run(
            [sys.executable, wine.__file__, 'build', str(Path(wine.__file__).parent)],
            text=True, capture_output=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('поза репозиторієм', result.stderr)

    @patch('pwd.getpwuid')
    @patch('os.getgroups', return_value=[20])
    def test_trial_configuration(self, groups, user):
        user.return_value.pw_name = 'standarduser'
        self.fixture('touch success')
        run = wine.build(self.root, self.spec)
        log = (run / 'build.log').read_text()
        self.assertIn('--enable-archs=i386,x86_64', log)
        self.assertIn('--without-freetype', log)

    def smoke_guard(self, user, console, **extra):
        script = Path(__file__).with_name('smoke-wine.sh')
        probe = """
            id() {
                case "$1" in
                    -un) echo "$ACCOUNT" ;;
                    -Gn) echo "$GROUPS_TEST" ;;
                    -u|-ru) echo 501 ;;
                    *) exit 2 ;;
                esac
            }
            stat() { echo "$CONSOLE"; }
            . "$0"
        """
        env = {'ACCOUNT': user, 'CONSOLE': console,
               'GROUPS_TEST': 'staff admin' if user == 'localuser' else 'staff'}
        result = subprocess.run(['/bin/sh', '-c', probe, str(script.absolute())],
                                env=env | extra, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        return result.stderr

    def test_smoke_accounts(self):
        for user in ('localuser', 'standarduser'):
            with self.subTest(user=user):
                self.assertIn('Вкажіть каталог build', self.smoke_guard(user, user))
        self.assertIn('графічний сеанс', self.smoke_guard('localuser', 'standarduser'))
        self.assertIn('без sudo', self.smoke_guard('standarduser', 'standarduser', SUDO_USER='localuser'))

    @patch('pwd.getpwuid')
    def test_build_with_freetype(self, user):
        user.return_value.pw_name = 'localuser'
        self.fixture('touch success')
        library = self.root / 'freetype/lib/libfreetype.6.dylib'
        library.parent.mkdir(parents=True)
        library.write_bytes(b'fixture')
        include = self.root / 'freetype/include/freetype2'
        include.mkdir(parents=True)
        (include / 'ft2build.h').touch()
        run = wine.build(self.root, self.spec, freetype=self.root / 'freetype')
        log = (run / 'build.log').read_text()
        self.assertIn('--with-freetype', log)
        self.assertNotIn('--without-freetype', log)
        self.assertIn(str(library), log)
        self.assertEqual((run / 'freetype').resolve(), library.parents[1].resolve())

    @patch('pwd.getpwuid')
    def test_missing_freetype(self, user):
        user.return_value.pw_name = 'localuser'
        with self.assertRaisesRegex(FileNotFoundError, 'FreeType'):
            wine.build(self.root, self.spec, freetype=self.root / 'missing')
        self.assertEqual(list(self.root.iterdir()), [self.archive])

    def test_build_progress(self):
        self.fixture('echo compiling')
        with patch('pwd.getpwuid') as user, patch('sys.stderr', new_callable=io.StringIO) as progress:
            user.return_value.pw_name = 'localuser'
            run = wine.build(self.root, self.spec)
        self.assertIn('compiling', progress.getvalue())
        self.assertIn(str(run / 'build.log'), progress.getvalue())
        self.assertIn('compiling', (run / 'build.log').read_text())

    @patch('pwd.getpwuid')
    def test_font_tool_loads_rpath_library(self, user):
        user.return_value.pw_name = 'localuser'
        prefix = self.root / 'local freetype'
        include = prefix / 'include/freetype2'
        include.mkdir(parents=True)
        (include / 'ft2build.h').touch()
        lib = prefix / 'lib'
        lib.mkdir()
        subprocess.run(
            ['clang', '-arch', 'x86_64', '-dynamiclib', '-install_name',
             '@rpath/libfreetype.6.dylib', '-o', str(lib / 'libfreetype.6.dylib'),
             '-x', 'c', '-'], input='int probe(void) { return 0; }', text=True, check=True,
        )
        (lib / 'libfreetype.dylib').symlink_to('libfreetype.6.dylib')
        (prefix / 'probe.c').write_text('int probe(void); int main(void) { return probe(); }')
        self.fixture('mkdir -p tools/sfnt2fon && $(CC) ../freetype/probe.c '
                     '$(FREETYPE_LIBS) -o tools/sfnt2fon/sfnt2fon && tools/sfnt2fon/sfnt2fon')
        wine.build(self.root, self.spec, freetype=prefix)

    @patch('pwd.getpwuid')
    def test_missing_gnutls(self, user):
        user.return_value.pw_name = 'localuser'
        with self.assertRaisesRegex(FileNotFoundError, 'GnuTLS'):
            wine.build(self.root, self.spec, gnutls=self.root / 'missing')
        self.assertEqual(list(self.root.iterdir()), [self.archive])

    def tls_prefix(self):
        prefix = self.root / 'local tls'
        for name in ('include/gnutls/gnutls.h', 'lib/libgnutls.30.dylib'):
            target = prefix / name
            target.parent.mkdir(parents=True)
            target.touch()
        return prefix

    @patch('pwd.getpwuid')
    def test_gnutls_build(self, user):
        user.return_value.pw_name = 'localuser'
        prefix = self.tls_prefix()
        self.fixture('touch success', r'''set -eu
test -f ../gnutls/include/gnutls/gnutls.h
test "$GNUTLS_CFLAGS" = "-I../gnutls/include"
test "$GNUTLS_LIBS" = "-L../gnutls/lib -lgnutls"
mkdir include
echo "#define SONAME_LIBGNUTLS \"$ac_cv_lib_soname_gnutls\"" > include/config.h
echo '#define HAVE_GNUTLS_CIPHER_INIT 1' >> include/config.h''')
        run = wine.build(self.root, self.spec, gnutls=prefix)
        self.assertIn('--with-gnutls', (run / 'build.log').read_text())
        self.assertTrue((run / 'build/success').exists())

    @patch('pwd.getpwuid')
    def test_gnutls_without_cipher_support(self, user):
        user.return_value.pw_name = 'localuser'
        self.fixture('touch success', r'''mkdir include
echo "#define SONAME_LIBGNUTLS \"$ac_cv_lib_soname_gnutls\"" > include/config.h''')
        with self.assertRaisesRegex(ValueError, 'HAVE_GNUTLS_CIPHER_INIT'):
            wine.build(self.root, self.spec, gnutls=self.tls_prefix())
        self.assertFalse(list(self.root.glob('*/build/success')))

    def patch_fixture(self):
        self.fixture('touch success', 'test -f ../wine-11.0/ready || exit 3')
        name = '0001-ready.patch'
        data = (b'diff --git a/ready b/ready\nnew file mode 100644\n'
                b'--- /dev/null\n+++ b/ready\n@@ -0,0 +1 @@\n+ok\n')
        (self.root / name).write_bytes(data)
        (self.root / 'series').write_text(name + '\n')
        self.spec['patches'] = [{'file': name, 'sha256': hashlib.sha256(data).hexdigest()}]

    @patch('pwd.getpwuid')
    def test_patch_before_configure(self, user):
        import json
        user.return_value.pw_name = 'localuser'
        self.patch_fixture()
        run = wine.build(self.root, self.spec, patch_dir=self.root)
        manifest = json.loads((run / 'manifest.json').read_text())
        self.assertEqual(manifest['wine'], self.spec)
        self.assertTrue((run / 'build/success').exists())

    @patch('pwd.getpwuid')
    def test_patch_reject_changes(self, user):
        user.return_value.pw_name = 'localuser'
        self.patch_fixture()
        (self.root / '0001-ready.patch').write_text('bad')
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            wine.build(self.root, self.spec, patch_dir=self.root)
        (self.root / 'series').write_text('../bad.patch\n')
        with self.assertRaisesRegex(ValueError, 'series'):
            wine.build(self.root, self.spec, patch_dir=self.root)
        self.assertFalse(list(self.root.glob('*/build/Makefile')))

    def test_patch_signature_required(self):
        self.spec.update(signature='missing.sign', signature_sha256='0' * 64, fingerprint='A' * 40)
        with self.assertRaises(FileNotFoundError):
            wine.verify(self.root, self.spec)

    @patch('pwd.getpwuid')
    def test_patch_incompatible(self, user):
        user.return_value.pw_name = 'localuser'
        self.patch_fixture()
        data = b'diff --git a/missing b/missing\n--- a/missing\n+++ b/missing\n@@ -1 +1 @@\n-old\n+new\n'
        (self.root / '0001-ready.patch').write_bytes(data)
        self.spec['patches'][0]['sha256'] = hashlib.sha256(data).hexdigest()
        with self.assertRaises(subprocess.CalledProcessError):
            wine.build(self.root, self.spec, patch_dir=self.root)
        self.assertFalse(list(self.root.glob('*/build/Makefile')))

    @patch('pwd.getpwuid')
    def test_manifest_wow64cpu(self, user):
        import json
        user.return_value.pw_name = 'localuser'
        path = 'dlls/wow64cpu/x86_64-windows/wow64cpu.dll'
        self.fixture(f'mkdir -p dlls/wow64cpu/x86_64-windows && echo test > {path}')
        run = wine.build(self.root, self.spec)
        manifest = json.loads((run / 'manifest.json').read_text())
        self.assertEqual(manifest['artifacts'][path], hashlib.sha256(b'test\n').hexdigest())
