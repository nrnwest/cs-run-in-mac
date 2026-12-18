import io
import signal
import subprocess
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class ProcessTests(unittest.TestCase):
    def test_targets(self):
        help_text = subprocess.check_output(['make'], cwd=ROOT, text=True)
        for action in ('status', 'stop', 'kill'):
            self.assertIn('make ' + action, help_text)
            cmd = subprocess.check_output(['make', '-n', action], cwd=ROOT, text=True)
            self.assertIn('scripts/processes.py ' + action, cmd)

    def test_actions(self):
        from scripts import processes
        rows = r"""501 11 /Applications/CS Mac.app/Contents/MacOS/CSMac
501 12 C:\Program Files (x86)\Steam\Steam.exe
501 13 steamwebhelper.exe
501 14 hl.exe
501 15 /tmp/runtime/bin/wineserver
501 16 wine64-preloader
502 17 wine
501 18 /Applications/Steam.app/Contents/MacOS/steam_osx
501 19 /tmp/wine/python3
501 20 wine
501 21 wine-notes
"""
        expected = [11, 12, 13, 14, 15, 16, 20]
        for action, sig in [('status', None), ('stop', signal.SIGTERM), ('kill', signal.SIGKILL)]:
            with patch('os.getuid', return_value=501), patch('subprocess.check_output', return_value=rows), \
                    patch('os.kill') as send, redirect_stdout(io.StringIO()) as output:
                processes.main(action)
                self.assertEqual([int(line.split()[0]) for line in output.getvalue().splitlines()], expected)
                self.assertEqual([call.args for call in send.call_args_list],
                                 [(pid, sig) for pid in expected] if sig else [])

    def test_empty(self):
        from scripts import processes
        with patch('subprocess.check_output', return_value=''), patch('os.kill') as send, \
                redirect_stdout(io.StringIO()) as output:
            processes.main('kill')
            self.assertTrue(output.getvalue().strip())
            send.assert_not_called()

    def test_helpers_and_cs2(self):
        from scripts import processes
        rows = r"""501 89 C:\windows\system32\explorer.exe
501 90 C:\windows\system32\winedevice.exe
501 91 C:\Steam\cs2.exe
501 92 /Users/demo/Applications/Steam Wine.app/Contents/MacOS/SteamWine
502 93 C:\windows\system32\explorer.exe
501 94 /tmp/explorer.exe
501 95 /tmp/winedevice.exe
501 96 /Applications/Steam.app/Contents/MacOS/steam_osx
501 97 C:\windows\system32\services.exe
501 98 C:\windows\system32\plugplay.exe
501 99 C:\windows\system32\svchost.exe
501 100 C:\windows\system32\rpcss.exe
501 101 /tmp/svchost.exe
"""
        for action, sig in [('status', None), ('stop', signal.SIGTERM), ('kill', signal.SIGKILL)]:
            with patch('os.getuid', return_value=501), patch('os.geteuid', return_value=501), \
                    patch('subprocess.check_output', return_value=rows), patch('os.kill') as send, \
                    redirect_stdout(io.StringIO()) as output:
                processes.main(action)
                expected = [89, 90, 91, 92, 97, 98, 99, 100]
                self.assertEqual(len(output.getvalue().splitlines()), len(expected))
                self.assertEqual([int(line.split()[0]) for line in output.getvalue().splitlines()], expected)
                self.assertEqual([call.args for call in send.call_args_list],
                                 [(pid, sig) for pid in expected] if sig else [])
