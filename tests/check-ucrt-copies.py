"""Перевірити копіювання бітів у трьох функціях i386 до компонування."""
import re
import subprocess
import sys

names = {'_cs_acos', '_cs_trig', '___libm_sse2_sqrt_precise'}
inline = '--inline' in sys.argv
helpers = {'_cs_acos', '_cs_trig'}
if inline:
    names = (names - helpers) | {'___libm_sse2_' + f for f in ('sin', 'cos', 'acos')}
counts = {}
current = None
output = subprocess.check_output(['i686-w64-mingw32-objdump', '-dr', sys.argv[1]], text=True)
for line in output.splitlines():
    symbol = re.match(r'^[0-9a-f]+ <([^>]+)>:', line)
    if symbol:
        current = symbol[1]
        if inline and current in helpers:
            raise SystemExit(f'RED — залишилася функція {current}')
        if current in names:
            counts.setdefault(current, 0)
    if current in names and re.search(r'\bDISP32\s+_memcpy\b', line):
        counts[current] += 1
if counts.keys() != names:
    raise SystemExit('Немає усіх потрібних символів у math.o')
print(counts)
if any(counts.values()):
    raise SystemExit('RED — залишилися зовнішні виклики memcpy')
