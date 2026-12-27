import json
import os
import plistlib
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

    def test_coverage(self):
        session = '["12:00:00","12:00:01"]'
        power = sample("12:00:00", 8, 100) + sample("12:00:01", 9, 2000000100)
        log = batch("12:00:00.990", 95, "110,1," + ",".join(["10,1"] * 94))
        result = self.analyze(log, session, power)
        self.assertEqual(result["hud"]["ge_100"], 1)
        self.assertEqual(result["hud"]["max_ms"], 110)
        self.assertEqual(result["ge_100"], 0)
        pairs = ",".join(["10,1"] * 10)
        result = self.analyze(batch("12:00:00.100", 10, pairs) + batch("12:00:00.900", 90, pairs), session)
        self.assertAlmostEqual(result["coverage"], .2)
        self.assertIsNone(result["session_fps"])

    def test_complete_session(self):
        log = batch("12:00:01.000", 100, ",".join(["10,1"] * 100))
        result = self.analyze(log, '["12:00:00","12:00:01"]')
        self.assertAlmostEqual(result["coverage"], 1.)
        self.assertAlmostEqual(result["session_fps"], 100.)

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

    def test_offset(self):
        log = ''.join(batch(f'12:00:0{i}.000', i, '1000,3') for i in range(1, 5))
        power = ''.join(sample(f'12:00:0{i}', i, i * 1000) for i in range(2, 7))
        r = self.analyze(log, power=power)
        self.assertTrue(any('зміщ' in warning for warning in r['warnings']))
        self.assertEqual(r['power']['seconds'], 2)
        self.assertEqual(r['frames'], 2)
        self.analyze(log, power=sample('12:00:10', 1, 0) + sample('12:00:11', 2, 1), error=True)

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


class IsolationTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.work, self.lab = [self.profile(name) for name in ("work", "lab")]

    def profile(self, name):
        root = self.root / name
        paths = {key: root / key for key in ("launcher", "prefix", "dxmt", "metal")}
        paths["profile"] = paths["prefix"] / "userdata"
        for path in paths.values():
            path.mkdir(parents=True)
        contents = paths["launcher"] / "Contents"
        contents.mkdir()
        (contents / "Info.plist").write_bytes(plistlib.dumps({"SteamWinePrefix": str(paths["prefix"])}))
        config = paths["profile"] / "cs2_video.txt"
        config.touch()
        return dict({k: str(v) for k, v in paths.items()}, settings=[str(config)])

    def check(self, valid=False, observed=True, dxmt=True):
        data = {"work": self.work, "test": self.lab}
        if dxmt:
            data["observed_dxmt"] = self.lab["dxmt"] if dxmt is True else dxmt
        if observed:
            data["observed_metal"] = self.lab["metal"] if observed is True else observed
        manifest = self.root / "profiles.json"
        manifest.write_text(json.dumps(data))
        result = subprocess.run([sys.executable, "-B", str(SCRIPT.with_name("isolation.py")), str(manifest)],
                                capture_output=True, text=True, timeout=10)
        if valid:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("isolation.py: error:", result.stderr)

    def test_separate(self):
        self.check(valid=True)

    def test_bad_dxmt(self):
        self.check(dxmt=False)
        self.check(dxmt=self.work["dxmt"])

    def test_shared_metal(self):
        self.lab["metal"] = self.work["metal"]
        self.check()

    def test_missing_observation(self):
        self.check(observed=False)

    def test_alias_and_nested_cache(self):
        alias = self.root / "alias"
        alias.symlink_to(self.work["profile"])
        self.lab["dxmt"] = str(alias)
        self.check()

    def test_hardlinked_config(self):
        alias = Path(self.lab["profile"]) / "copy.cfg"
        os.link(self.work["settings"][0], alias)
        self.lab["settings"] = [str(alias)]
        self.check()

    def test_wrong_launcher_prefix(self):
        self.lab["launcher"] = self.profile("other")["launcher"]
        self.check()

    def test_nested_link_in_cache(self):
        cache = Path(self.lab["metal"]) / "lib"
        cache.mkdir()
        (cache / "functions.data").symlink_to(self.work["settings"][0])
        self.check()

    def test_mismatched_metal(self):
        self.check(observed=self.work["metal"])
