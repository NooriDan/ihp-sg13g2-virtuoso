#!/usr/bin/env python3
"""Test cases for every PCell -> cases.json (KLayout side) and cases.il (Virtuoso side)."""
import json, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../gen'))
from devices import DEVICES, FIXED, SYMBOLS
from conf import load
D = json.load(open(sys.argv[1]))['pcells']; out = sys.argv[2]; only = sys.argv[3:]
CASES = load('layout_cases'); VAR, SCH = CASES['layout'], CASES['schematic']
k, il, js = 0, [], []
for cell, cls in DEVICES.items():
    if only and cell not in only: continue
    for i, v in enumerate([{}] + (VAR.get(cls, []))):
        n = f'{cell}__{i}'
        js.append(dict(name=n, cell=cls, params={**FIXED.get(cell, {}), **v}))
        known = {p['name']: p for p in D[cls]}; prs = []
        for a, x in v.items():
            if a not in known: sys.exit(f'{cls} has no parameter {a}')
            if type(known[a]['default']) is not type(x): sys.exit(f'{cls}.{a}: test value type differs')
            ty = 'boolean' if isinstance(x, bool) else 'int' if isinstance(x, int) else 'string'
            prs.append('("%s" "%s" %s)' % (a, ty, ('t' if x else 'nil') if ty == 'boolean' else x if ty == 'int' else '"%s"' % x))
        il.append('("%s" "%s" (%s))' % (n, cell, ' '.join(prs)))
# cells with a symbol but no layout: only netlisted
for cell in SYMBOLS:
    if cell not in DEVICES and (not only or cell in only):
        for i, v in enumerate([{}] + SCH.get(cell, [])):
            il.append('("%s__%d" "%s" (%s))' % (cell, i, cell, ' '.join('("%s" "string" "%s")' % x for x in v.items())))
json.dump(js, open(out + '/cases.json', 'w'), indent=1)
open(out + '/cases.il', 'w').write("sgCases = '(\n" + '\n'.join(il) + '\n)\n')
print(len(js), 'cases')
