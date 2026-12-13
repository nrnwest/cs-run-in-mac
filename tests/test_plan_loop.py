import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / '.agents/skills/plan-loop/scripts/codex_review.py'


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='plan loop ')
        self.root = Path(self.tmp.name)
        self.plan = self.root / 'plan file.md'
        self.plan.write_text('План', encoding='utf-8')
        self.fake = self.root / 'codex'
        self.fake.write_text('#!/usr/bin/env python3\nimport os,sys,time\nif os.getenv("FAKE_TIMEOUT"): time.sleep(5)\nif os.getenv("FAKE_EXIT"): sys.exit(1)\np=sys.argv[sys.argv.index("-o")+1]\nopen(p,"w").write(os.environ["FAKE_RESULT"])\n', encoding='utf-8')
        self.fake.chmod(0o755)
        self.env = os.environ | {'PATH': str(self.root) + os.pathsep + os.environ['PATH'], 'FAKE_RESULT': json.dumps({'verdict': 'APPROVED', 'summary': 'Добре', 'findings': []})}

    def tearDown(self):
        self.tmp.cleanup()

    def run_review(self, *args, **env):
        return subprocess.run(['python3', str(SCRIPT), str(self.plan), *map(str, args)], env=self.env | env, capture_output=True, text=True)

    def test_prompt_uses_current_project_plan_path(self):
        self.fake.write_text('#!/usr/bin/env python3\nimport os,sys\nassert "docs/plans/AGENT_PLAN.md" in sys.argv[-1]\np=sys.argv[sys.argv.index("-o")+1]\nopen(p,"w").write(os.environ["FAKE_RESULT"])\n', encoding='utf-8')
        self.assertEqual(self.run_review(1).returncode, 0)

    def test_success_and_repeat(self):
        self.assertEqual(self.run_review(1).returncode, 0)
        self.assertNotEqual(self.run_review(1).returncode, 0)

    def test_invalid_and_contradictory(self):
        for result in ('{}', '{', json.dumps({'verdict': 'APPROVED', 'summary': 'x', 'findings': [{'id': 'problem', 'severity': 'blocking', 'description': 'x', 'resolved': False, 'evidence': [{'path': 'x', 'lines': '1', 'reason': 'x'}]}]})):
            self.assertNotEqual(self.run_review(1, FAKE_RESULT=result).returncode, 0)

    def test_failed_process_timeout_and_round_limit(self):
        self.assertNotEqual(self.run_review(1, FAKE_EXIT='1').returncode, 0)
        self.assertNotEqual(self.run_review(1, FAKE_TIMEOUT='1', PLAN_LOOP_TIMEOUT='0.1').returncode, 0)
        self.assertNotEqual(self.run_review(2).returncode, 0)
        self.assertNotEqual(self.run_review(17).returncode, 0)

    def test_open_issue_requires_explicit_resolution(self):
        issue = {'id': 'problem', 'severity': 'blocking', 'description': 'x', 'resolved': False, 'evidence': [{'path': 'x', 'lines': '1', 'reason': 'x'}]}
        result = json.dumps({'verdict': 'REVISE', 'summary': 'x', 'findings': [issue]})
        self.assertEqual(self.run_review(1, FAKE_RESULT=result).returncode, 0)
        self.assertNotEqual(self.run_review(2).returncode, 0)
        issue['resolved'] = True
        result = json.dumps({'verdict': 'APPROVED', 'summary': 'x', 'findings': [issue]})
        self.assertEqual(self.run_review(2, FAKE_RESULT=result).returncode, 0)

    def test_ledger_write_failure(self):
        reviews = self.root / 'reviews'
        reviews.mkdir()
        (reviews / 'plan file-ledger.json').mkdir()
        self.assertNotEqual(self.run_review(1).returncode, 0)


if __name__ == '__main__':
    unittest.main()
