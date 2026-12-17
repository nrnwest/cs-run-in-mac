"""Перевірити лічильники оптимізації за кадрами геометрії."""
import csv
import sys

with open(sys.argv[1]) as stream:
    rows = list(csv.DictReader(stream))
for row in rows[1:9]:
    assert int(row.get('array_checks', -1)) == 1, row
assert int(rows[9]['array_checks']) > 0
assert int(rows[12]['array_checks']) == 1
assert int(rows[10].get('state_skips', -1)) >= 598, rows[10]
assert int(rows[11]['state_skips']) == 0
