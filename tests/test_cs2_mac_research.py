import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / ".agents/skills/cs2-mac-research/scripts/analyze.py"


def batch(time, index, pairs, pid=42):
    return f"2026-12-18 {time} wine[{pid}:45] metal-HUD: {index},100,200,{pairs}\n"


def sample(time, seconds, energy, marker=123):
    return f"{time} {seconds} 1 2 3 {energy} 1 2 3 4 500 {marker}\n"


class ResearchTest(unittest.TestCase):
    def analyze(self, log, session=None, power=None, error=False):
        with tempfile.TemporaryDirectory() as path:
            root = Path(path)
            hud = root / "hud.log"
            hud.write_text(log)
            args = [sys.executable, "-B", str(SCRIPT), str(hud)]
            for flag, data in [("--session", session), ("--power", power)]:
                if data is not None:
                    file = root / flag[2:]
                    file.write_text(data)
                    args.extend([flag, str(file)])
            result = subprocess.run(args, text=True, capture_output=True, timeout=10)
            if error:
                self.assertEqual(result.returncode, 2)
                self.assertIn("analyze.py: error:", result.stderr)
                return
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)

    def test_tail(self):
        r = self.analyze("noise\n" + batch("12:00:01.100", 101, "10,6," * 99 + "110,8"))
        self.assertAlmostEqual(r["fps"], 100000 / 1100)
        self.assertAlmostEqual(r["low_1_fps"], 1000 / 110)
        self.assertEqual(r["p99_ms"], 10)
        self.assertEqual(r["gpu_mean_ms"], 6.02)
        self.assertEqual([r[k] for k in ("over_12_5", "ge_50", "ge_100")], [1, 1, 1])
        self.assertIsNone(r["power"])

    def test_session_and_energy(self):
        log = batch("12:00:01.000", 4, "10,1,50,5,100,6")
        power = sample("12:00:00", 8, 100) + sample("12:00:01", 9, 2000000100)
        r = self.analyze(log, '["12:00:00","12:00:01",[]]', power)
        self.assertEqual(r["frames"], 2)
        self.assertEqual(r["max_ms"], 50)
        self.assertEqual(r["power"]["cpu_w"], 2)
        self.assertTrue(r["warnings"])

    def test_gaps(self):
        r = self.analyze(batch("12:00:00.010", 1, "10,1") + batch("12:00:02.000", 8, "10,1"))
        self.assertEqual(r["frames"], 2)
        self.assertEqual(r["id_gaps"], 1)
        self.assertEqual(r["timing_gaps"], 1)

    def test_invalid(self):
        log = batch("12:00:00.010", 1, "10,1")
        for data in ["", log + log, log + batch("12:00:00.020", 2, "10,1", 43)] + [
            batch("12:00:00.010", 1, p) for p in ("10", "0,1", "nan,1", "10,-1", "10,inf")
        ]:
            with self.subTest(data=data):
                self.analyze(data, error=True)
        for end in [sample("12:00:01", 2, 4, 99), sample("12:00:01", 2, 0)]:
            self.analyze(log, power=sample("12:00:00", 1, 1) + end, error=True)

    def test_consistent_id_convention(self):
        for indexes, gaps in [([1, 2, 4], 0), ([1, 3, 6], 0), ([1, 3, 5], 1)]:
            log = "".join(batch(f"12:00:00.{t}", i, "10,1," * (n - 1) + "10,1")
                          for n, (t, i) in enumerate(zip(["010", "030", "060"], indexes), 1))
            self.assertEqual(self.analyze(log)["id_gaps"], gaps)
