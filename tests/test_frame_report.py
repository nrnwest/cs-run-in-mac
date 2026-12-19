import unittest


class FrameReportTests(unittest.TestCase):
    def test_separate_focus_and_slow_frames(self):
        from scripts.frame_report import summarize
        rows = [dict(foreground=1, frame_us=10000, swap_us=1000, sync_us=2000),
                dict(foreground=0, frame_us=50000, swap_us=40000, sync_us=0),
                dict(foreground=1, frame_us=30000, swap_us=4000, sync_us=1000)]
        result = summarize(rows, 1)
        self.assertEqual(result['frames'], 2)
        self.assertEqual(result['fps'], 50)
        self.assertEqual(result['p95_ms'], 30)
        self.assertEqual(result['over_20ms'], 1)
        self.assertEqual(result['slow_swap_ms'], 4)
        self.assertEqual(result['slow_sync_ms'], 1)
        self.assertEqual(result['slow_other_ms'], 25)
        self.assertEqual(summarize(rows, 0)['fps'], 20)
        self.assertEqual(summarize([], 1), {})

    def test_batch_and_write(self):
        from scripts.frame_report import summarize
        row = dict(foreground=1, frame_us=30000, swap_us=4000, sync_us=1000,
                   batch_flush_us=7000, previous_write_us=500)
        result = summarize([row], 1)
        self.assertEqual(result['slow_batch_flush_ms'], 7)
        self.assertEqual(result['slow_previous_write_ms'], .5)
        self.assertEqual(result['slow_other_ms'], 17.5)
