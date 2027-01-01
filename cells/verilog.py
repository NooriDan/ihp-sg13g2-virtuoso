#!/usr/bin/env python3
"""make cells-verilog: the functional view of every cell goes through Icarus Verilog alone, so that each holds all it needs. verilog.py <library>"""
import json, os, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE + '/../gen']
from conf import site
W = site('WORK'); L = sys.argv[1]; D = f'{W}/run/cells/{L}'; cells = json.load(open(f'{W}/gen/cells/{L}/cells.json'))['tops']
if not shutil.which('iverilog'): print(f'{L}: no iverilog here, the Verilog is not checked'); sys.exit()
bad = []
for n in cells:
    p = subprocess.run(['iverilog', '-g2012', '-gspecify', '-t', 'null', '-s', n, f'{D}/{n}/functional/verilog.v'], capture_output=True, text=True)
    if p.returncode: bad.append(f'{n}: ' + next((l for l in p.stderr.split('\n') if 'warning' not in l), '?'))
for b in bad[:10]: print('  ' + b)
print(f'{L}: {len(cells) - len(bad)} of {len(cells)} functional views compile with Icarus Verilog'); print(f'{"FAIL" if bad else "PASS"}  {L} Verilog'); sys.exit(bool(bad))
