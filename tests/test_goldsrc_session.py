from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest


class GoldSrcSession(unittest.TestCase):
    def check(self, events, valid=False, stale=False, since=None, retry=False):
        with tempfile.TemporaryDirectory() as tmp:
            drive = Path(tmp) / 'drive_c'
            logs = drive / 'Program Files (x86)/Steam/logs'
            logs.mkdir(parents=True)
            data = ''
            for app, mod, level in [(10, 'cstrike', 'de_dust2'), (80, 'czero', 'de_dust2_cz')]:
                data += f'[2026-12-19 10:00:00] AppID {app} adding PID {app} as a tracked process "C:\\hl.exe" -game {mod} +map {level}\n'
                if retry:
                    data += f'AppID {app} no longer tracking PID {app}, exit code -1073740791\n'
                    data += f'[2026-12-19 10:00:00] AppID {app} adding PID {app} as a tracked process "C:\\hl.exe" -game {mod} +map {level}\n'
                for event in events:
                    if event == 'map':
                        data += f'game server initiate [{app}]\n'
                    elif event == 'reuse':
                        data += f'AppID {app} adding PID {app} as a tracked process "C:\\other.exe"\n'
                    else:
                        data += f'AppID {app} no longer tracking PID {app}, exit code {event}\n'
                path = drive / f'CSMac-frames-{app}-7-2.csv'
                path.write_text('foreground,frame_us,batches,stream_enabled\n' + '1,10000,1,1\n' * 100)
                import datetime
                stamp = datetime.datetime(2026, 12, 19, 9 if stale else 10, 1).timestamp()
                os.utime(path, (stamp, stamp))
            (logs / 'gameprocess_log.txt').write_text(data)
            result = subprocess.run([sys.executable, '-B', Path(__file__).with_name('check-goldsrc.py'), tmp,
                                     *(['--since', since] if since else ['--archive'])],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode == 0, valid, result.stderr)

    def test_sessions(self):
        self.check(['map', 0], valid=True)
        for events in (['map', -1073740791, 'reuse', 0], [0, 'map'], ['map', 'reuse', 0]):
            with self.subTest(events=events):
                self.check(events)
        self.check(['map', 0], stale=True)

    def test_current_run(self):
        self.check(['map', 0], since='2026-12-19T10:00:00', valid=True)
        self.check(['map', 0], since='2026-12-19T10:00:01')
        self.check(['map', 0], since='2026-12-19T09:59:59', retry=True)
