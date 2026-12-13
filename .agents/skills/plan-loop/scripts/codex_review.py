#!/usr/bin/env python3
import fcntl
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
ROOT = SKILL.parents[1]


def fail(message):
    raise ValueError(message)


def atomic_json(path, value):
    fd, name = tempfile.mkstemp(dir=path.parent, prefix='.plan-loop-')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.write('\n')
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def validate(report, previous):
    if not isinstance(report, dict) or set(report) != {'verdict', 'summary', 'findings'} or report['verdict'] not in ('APPROVED', 'REVISE') or not isinstance(report['summary'], str) or not isinstance(report['findings'], list):
        fail('Некоректна структура звіту')
    ids = set()
    for issue in report['findings']:
        if not isinstance(issue, dict) or set(issue) != {'id', 'severity', 'description', 'resolved', 'evidence'}:
            fail('Некоректна структура зауваження')
        ident = issue['id']
        if not isinstance(ident, str) or not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', ident) or ident in ids:
            fail('Некоректний або повторний ID')
        ids.add(ident)
        if issue['severity'] not in ('blocking', 'nit') or not isinstance(issue['description'], str) or not issue['description'].strip() or type(issue['resolved']) is not bool or not isinstance(issue['evidence'], list):
            fail('Некоректні поля зауваження')
        if issue['resolved'] and ident not in previous:
            fail('Нове зауваження не можна позначити вирішеним')
        if (issue['severity'] == 'blocking' or issue['resolved']) and not issue['evidence']:
            fail('Зауваження потребує доказів')
        for evidence in issue['evidence']:
            if not isinstance(evidence, dict) or set(evidence) != {'path', 'lines', 'reason'} or not all(isinstance(v, str) and v.strip() for v in evidence.values()):
                fail('Некоректний доказ')
    if not set(previous).issubset(ids):
        fail('Попередні зауваження відсутні у звіті')
    active = any(i['severity'] == 'blocking' and not i['resolved'] for i in report['findings'])
    if (report['verdict'] == 'APPROVED') == active:
        fail('Вердикт суперечить зауваженням')


def main():
    if len(sys.argv) != 3:
        fail('Використання: codex_review.py <план> <раунд>')
    plan = Path(sys.argv[1]).resolve(strict=True)
    if not plan.is_file():
        fail('План має бути файлом')
    round_number = int(sys.argv[2])
    maximum = int(os.environ.get('PLAN_LOOP_MAX_ROUNDS', '16'))
    timeout = float(os.environ.get('PLAN_LOOP_TIMEOUT', '900'))
    if maximum < 1 or round_number < 1 or round_number > maximum or not math.isfinite(timeout) or timeout <= 0:
        fail('Некоректний номер раунду, ліміт або timeout')
    directory = plan.parent / 'reviews'
    directory.mkdir(mode=0o700, exist_ok=True)
    ledger_path = directory / (plan.stem + '-ledger.json')
    report_path = directory / (plan.stem + f'-review-round-{round_number}.json')
    with (directory / (plan.stem + '.lock')).open('a') as lock:
        os.chmod(lock.name, 0o600)
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        ledger = json.loads(ledger_path.read_text(encoding='utf-8')) if ledger_path.exists() else {'rounds': []}
        rounds = ledger['rounds']
        if round_number != len(rounds) + 1 or report_path.exists():
            fail('Раунд пропущено, вже виконано або потрібне відновлення')
        previous = {i['id']: i for i in rounds[-1]['findings']} if rounds else {}
        prompt = ('Проведи незалежне рев’ю плану українською. Прочитай AGENTS.md та docs/plans/AGENT_PLAN.md, перевір план і докази. '
                  'Кожне попереднє зауваження поверни з тим самим ID; resolved=true лише після перевірки з доказом. '
                  'ID кожного зауваження — стабільний kebab-case з малих латинських літер і цифр, наприклад missing-tests. '
                  'Нові зауваження мають resolved=false. APPROVED лише без відкритих blocking. '
                  'Не змінюй файлів.\nПЛАН:\n' + plan.read_text(encoding='utf-8') + '\nРУБРИКА:\n' + (SKILL / 'rubric.md').read_text(encoding='utf-8') + '\nLEDGER:\n' + json.dumps(ledger, ensure_ascii=False))
        fd, output = tempfile.mkstemp(dir=directory, prefix='.review-')
        os.close(fd)
        try:
            result = subprocess.run(['codex', 'exec', '--ephemeral', '-s', 'read-only', '-C', str(ROOT), '--output-schema', str(SKILL / 'scripts/review-schema.json'), '-o', output, prompt], stdin=subprocess.DEVNULL, timeout=timeout, check=False)
            if result.returncode:
                fail('Codex завершився з помилкою')
            report = json.loads(Path(output).read_text(encoding='utf-8'))
            validate(report, previous)
            atomic_json(report_path, report)
            try:
                atomic_json(ledger_path, {'rounds': rounds + [report]})
            except Exception:
                report_path.unlink(missing_ok=True)
                raise
            print(f"ROUND={round_number} VERDICT={report['verdict']} REVIEW_FILE={report_path}")
        finally:
            Path(output).unlink(missing_ok=True)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as error:
        print(f'Помилка рев’ю: {error}', file=sys.stderr)
        sys.exit(1)
