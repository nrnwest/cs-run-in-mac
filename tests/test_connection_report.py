import tempfile
import unittest
from datetime import datetime
from pathlib import Path


class ConnectionReportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.logs = self.root / 'logs'
        self.logs.mkdir()
        self.game = self.logs / 'gameprocess_log.txt'
        self.game.write_text(
            '[2026-12-15 07:10:01] SSGL: game server initiate [10]\n'
            '[2026-12-15 07:40:00] AppID 10 adding PID 1200 as a tracked process "hl.exe" -steam -condebug\n'
            '[2026-12-15 07:40:12] SSGL: game server initiate [10]\n'
            '[2026-12-15 07:40:15] SSGL: game server connection term [12345/27015]\n'
            '[2026-12-15 07:41:00] SSGL: game server initiate [10]\n')
        self.now = datetime(2026, 12, 15, 7, 56, 20)

    def test_timeline(self):
        from scripts.connection_report import report
        (self.logs / 'connection_log.txt').write_text(
            '[2026-12-15 07:39:59] [LogOn] AsyncDisconnect()\n'
            '[2026-12-15 07:41:20] Using JWT secret\n')
        (self.logs / 'connection_log_0.txt').write_text('[2026-12-15 07:50:00] LogOff()\n')
        data = report(self.root, self.now)
        self.assertEqual(data['connection_seconds'], [3, 920])
        self.assertTrue(data['connected'])
        self.assertEqual(data['steam_events'], [])
        self.assertNotIn('secret', str(data))
        self.assertNotIn('12345', str(data))
        self.assertNotIn('27015', str(data))

    def test_disconnect(self):
        from scripts.connection_report import report
        with self.game.open('a') as f:
            f.write('[2026-12-15 07:41:40] SSGL: game server connection term [12345/27015]\n')
        (self.logs / 'connection_log.txt').write_text(
            '[2026-12-15 07:41:39] [Logged On, 4, 7] AsyncDisconnect()\n')
        data = report(self.root, self.now)
        self.assertFalse(data['connected'])
        self.assertEqual(data['connection_seconds'], [3, 40])
        self.assertEqual(data['steam_events'], ['07:41:39 disconnect'])

    def test_exit_and_no_double_count(self):
        from scripts.connection_report import report
        with self.game.open('a') as f:
            f.write('[2026-12-15 07:41:02] SSGL: game server initiate [10]\n'
                    '[2026-12-15 07:42:00] AppID 10 no longer tracking PID 1200, exit code 0\n')
        data = report(self.root, self.now)
        self.assertFalse(data['connected'])
        self.assertEqual(data['connection_seconds'], [3, 60])
        self.assertEqual(data['exit_code'], 0)

    def test_console_events_exclude_earlier_launch_and_chat(self):
        from scripts.connection_report import console_events
        log = self.root / 'qconsole.log'
        log.write_text('Server module initialized.\nReason:  WSAENOTSOCK\n'
                       'Server module initialized.\n'
                       'player : Unable to connect to Steam\n'
                       'WARNING: UDP_OpenSocket: port: 27005  bind: WSAEADDRINUSE\n'
                       'Connection accepted by 192.0.2.1:27015\n'
                       'Reason: Unable to connect to Steam\n')
        self.assertEqual(console_events(log), ['port_busy', 'accepted', 'steam_unavailable'])
        self.assertEqual(console_events(self.root / 'missing'), [])

    def test_log_cannot_confirm_session_without_process(self):
        from scripts.connection_report import report
        self.assertIsNone(report(self.root, self.now)['exit_code'])

    def test_stats_errors_are_separate_from_disconnects(self):
        from scripts.connection_report import report
        (self.logs / 'stats_log.txt').write_text(
            "[2026-12-15 07:39:59] [AppID 10] CAPIJobRequestUserStats - received error 'Failure' (2) from server\n"
            "[2026-12-15 07:40:00] [AppID 10] CAPIJobRequestUserStats - received error 'Failure' (2) from server\n"
            "[2026-12-15 07:40:01] [AppID 20] CAPIJobRequestUserStats - received error 'Failure' (2) from server\n"
            "[2026-12-15 07:41:30] [AppID 10] CAPIJobRequestUserStats - received error 'Failure' (2) from server\n")
        data = report(self.root, self.now)
        self.assertEqual(data['stats_errors'], ['07:40:00', '07:41:30'])
        self.assertEqual(data['steam_events'], [])

    def test_crash_and_server_disconnect_are_distinct(self):
        from scripts.connection_report import report
        with self.game.open('a') as f:
            f.write('[2026-12-15 07:42:00] SSGL: game server connection term [12345/27015]\n'
                    '[2026-12-15 07:42:05] AppID 10 no longer tracking PID 1200, exit code -1073741819\n')
        data = report(self.root, self.now)
        self.assertEqual(data['exit_hex'], '0xc0000005')
        self.assertEqual(data['connection_seconds'], [3, 60])
