import csv
import importlib.util
import tempfile
import unittest
from pathlib import Path


spec = importlib.util.spec_from_file_location('timedemo', Path(__file__).with_name('check-timedemo.py'))
timedemo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(timedemo)


class TimedemoTests(unittest.TestCase):
    def measure(self, times, focus=None):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / 'frames.csv'
            with path.open('w') as stream:
                writer = csv.writer(stream)
                writer.writerow(('calls', 'foreground', 'frame_us'))
                writer.writerow((1, 0, 900000))
                for i, t in enumerate(times):
                    writer.writerow((45000, int(i != focus), t))
            return timedemo.measure(path, 0, len(times))

    def test_tail(self):
        result = self.measure([8000]*198 + [12000, 28000])
        self.assertEqual((result['start'], result['p95'], result['p99']), (1, 8000, 8000))
        self.assertEqual((result['low1'], result['over20']), (50, 1))

    def test_lost_focus(self):
        with self.assertRaisesRegex(ValueError, 'фокус'):
            self.measure([8000]*100, 25)

    def test_budget_before_rounding(self):
        result = self.measure([8000]*297 + [8333, 8334, 8334])
        self.assertEqual(result['low1'], 120.0)
        self.assertFalse(result['within_budget'])
        self.assertTrue(self.measure([8333]*300)['within_budget'])

    def test_profile_quartiles(self):
        rows = [dict(calls=100000, frame_us=t, swap_us=100, batch_ns=2000000,
                     be_ns=800000, indexed_ns=300000, array_ns=100000)
                for t in (18000, 8000, 9000, 11000, 13000, 15000, 16000, 10000)]
        rows.append(dict(rows[0], calls=120000, frame_us=60000))
        fast, slow = timedemo.profile_quartiles(rows, 100000, 120000)
        self.assertEqual((fast['frames'], fast['frame_us'], slow['frame_us']), (2, 8500, 17000))
        self.assertEqual((slow['batch_us'], slow['be_us']), (2000, 800))
        with self.assertRaises(ValueError):
            timedemo.profile_quartiles(rows, 120000, 140000)
