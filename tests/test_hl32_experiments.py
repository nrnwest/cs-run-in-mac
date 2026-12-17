"""Перевірити походження експериментів та ізоляцію від серії релізу."""
import json
from pathlib import Path
import unittest

from scripts.patches import verified_series


ROOT = Path(__file__).resolve().parents[1]


class Hl32Experiments(unittest.TestCase):
    def test_isolated_series(self):
        lock = json.loads((ROOT / 'sources.lock').read_text())
        self.assertIn('experiment_hl32', lock)
        experiment = lock['experiment_hl32']
        release = lock['wine']['patches']
        self.assertEqual(experiment['base'], next(
            e['commit'] for e in release if e['file'] == '0018-ucrtbase-sse2.patch'))
        entries = experiment['patches']
        series = verified_series(ROOT / 'patches/experimental/hl32', entries)
        self.assertEqual([name for name, _ in series], [
            '0001-acos.patch', '0002-zero.patch', '0003-inline.patch', '0004-fill.patch'])
        for entry, (_, data) in zip(entries, series):
            self.assertTrue(data.startswith(f"From {entry['commit']} ".encode()))
        shipped = verified_series(ROOT / 'patches/wine', release)
        self.assertEqual([data for _, data in shipped[18:21]], [data for _, data in series[:3]])
        self.assertEqual([e['commit'] for e in release[18:21]], [e['commit'] for e in entries[:3]])
        self.assertNotIn(entries[3]['commit'], [e['commit'] for e in release])
        self.assertNotIn(series[3][1], [data for _, data in shipped])

    def test_long_frames_in_saved_runs(self):
        import csv
        directory = ROOT / 'tests/fixtures/timedemo'
        index = directory / 'hl32-stalls.csv'
        self.assertTrue(index.is_file(), 'Відсутній список довгих кадрів')
        with index.open() as stream:
            rows = list(csv.DictReader(stream))
        for name in ('base-107', 'valueprof-107', 'phase-mansion', 'wide-mansion',
                     'ucrt-before', 'ucrt-sse2', 'ucrt-repeat', 'span'):
            group = [r for r in rows if r['run'] == name]
            self.assertEqual(sum(r['frame'] == '23' for r in group), 1)
            near = [r for r in group if abs(int(r['elapsed_ms']) - 30000) <= 650]
            self.assertEqual(len(near), 1)
            self.assertNotEqual(near[0]['frame'], '23')
            if name == 'span':
                continue
            with (directory / (name + '.csv')).open() as stream:
                frames = list(csv.DictReader(stream))
            self.assertEqual([(i, r['frame_us'], r['swap_us']) for i, r in enumerate(frames)
                              if int(r['frame_us']) > 40000],
                             [(int(r['frame']), r['frame_us'], r['swap_us']) for r in group])

    def test_intervals(self):
        from hl32_intervals import intervals
        rows = ['start', 'slow 1 28.95 28.7', 'slow 2 28.95 29', 'slow 3 35.1 16',
                'math 1 28.96 1.1 32.2 9999', 'math 2 59.0 0.9 9.0 9999',
                'math 3 89.0 0.9 9.0 9999', 'math 4 95.0 0.9 9.0 9999']
        writes = ['30.1 user.reg', '30.1 system.reg', '60.05 user.reg']
        result = intervals(rows, writes)
        self.assertEqual([r[1] for r in result], ['system', 'user', 'none'])
        self.assertEqual(result[0][2:], [28.7, 29., 0., 1.1, 32.2])
        self.assertEqual(result[1][2:5], [0., 0., 0.])
        with self.assertRaises(ValueError):
            intervals(['start'], [])

    def test_recorded_intervals(self):
        import csv
        directory = ROOT / 'tests/fixtures/timedemo'
        for name, count in (('hl32-soak', 36), ('hl32-startup', 8)):
            path = directory / (name + '.csv')
            self.assertTrue(path.is_file(), f'Відсутній журнал {name}')
            with path.open() as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(len(rows), 4*count)
            for run in ('a1', 'b1', 'b2', 'a2'):
                group = [r for r in rows if r['run'] == run]
                self.assertEqual([int(r['second']) for r in group],
                                 list(range(30, 30*count + 1, 30)))
                self.assertTrue(all(r['write'] in ('system', 'user', 'none') for r in group))
                self.assertTrue(all(float(r['math_ms']) > 0 for r in group))
