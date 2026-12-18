"""Перевірити вихід ярлика з підставним сервером Wine."""
import os
import signal
import sys
from pathlib import Path
import subprocess
import tempfile
import unittest


class SessionExit(unittest.TestCase):
    def test_wait_for_own_server(self):
        repo = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder).resolve()
            wine = home / 'bin/wine'
            wine.parent.mkdir()
            subprocess.run(['cc', '-x', 'c', '-', '-o', wine], input=b'''
#include <unistd.h>
int main(int argc, char **argv) {
    if (argc == 1) sleep(20);
    return 0;
}
''', check=True)
            app = home / 'Test Steam.app'
            prefix = home / 'isolated'
            steam = prefix / 'drive_c/Program Files (x86)/Steam/steam.exe'
            steam.parent.mkdir(parents=True)
            steam.touch()
            subprocess.run(['sh', repo / 'scripts/build-steam-app.sh', app, wine, prefix, '--unified'], check=True)
            s = prefix.stat()
            parent = Path('/private/tmp') / f'.wine-{os.getuid()}'
            if not parent.exists():
                parent.mkdir(mode=0o700)
                self.addCleanup(parent.rmdir)
            self.assertTrue(parent.is_dir() and not parent.is_symlink() and parent.stat().st_uid == os.getuid())
            server = parent / f'server-{s.st_dev:x}-{s.st_ino:x}'
            server.mkdir(mode=0o700)
            self.addCleanup(server.rmdir)
            def stop(child):
                if child.poll() is None:
                    child.terminate()
                child.wait(timeout=3)

            def helper(name, profile):
                child = subprocess.Popen([f'C:\\windows\\system32\\{name}.exe'], executable=wine,
                                         env={'WINEPREFIX': str(profile)})
                self.addCleanup(stop, child)
                return child

            own = helper('explorer', prefix)
            other = helper('explorer', home / 'other')
            game = helper('hl', prefix)
            with (server / 'lock').open('x') as lock:
                self.addCleanup((server / 'lock').unlink)
                with subprocess.Popen([sys.executable, '-I', '-B', '-c', """
import fcntl,sys
lock=open(sys.argv[1],"r+")
fcntl.lockf(lock,fcntl.LOCK_EX,1)
print("ready",flush=True)
sys.stdin.read()
""", lock.name], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as owner:
                    self.assertEqual(owner.stdout.readline().strip(), b'ready')
                    with subprocess.Popen([app / 'Contents/MacOS/SteamWine'], env=dict(os.environ, HOME=folder)) as launcher:
                        try:
                            with self.assertRaises(subprocess.TimeoutExpired):
                                launcher.wait(timeout=1)
                            self.assertIsNone(own.poll())
                            owner.stdin.close()
                            self.assertEqual(owner.wait(timeout=4), 0)
                            self.assertEqual(launcher.wait(timeout=5), 0)
                            self.assertEqual(own.wait(timeout=3), -signal.SIGTERM)
                            self.assertIsNone(other.poll())
                            self.assertIsNone(game.poll())
                        finally:
                            if launcher.poll() is None:
                                launcher.terminate()
                            if owner.poll() is None:
                                owner.terminate()
