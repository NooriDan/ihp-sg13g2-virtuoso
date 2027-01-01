#!/usr/bin/env python3
"""make cells-pins: every view of every cell has the pins, the directions and the size that IHP's LEF, CDL and Verilog files give. pins.py <library>"""
import collections, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, HERE + '/../gen']
import read
from conf import load, site
from generate import Library
def main():
    L = sys.argv[1]; W = site('WORK'); lib = Library(L, site('IHP'), f'{W}/gen/cells/{L}'); c = lib.c; views = collections.defaultdict(dict); pins = collections.defaultdict(dict); shapes = collections.defaultdict(list); extent = {}
    for l in open(f'{W}/run/cells/check/{L}/views.txt'):
        w = l.split()
        if w[0] == 'view': views[w[1]][w[2]] = [float(v) for v in w[3:7]]
        elif w[0] == 'extent': extent[w[1]] = [float(v) for v in w[2:6]]
        elif w[0] == 'pin':
            for b in read.expand(w[3]): pins[w[1], w[2]][b] = w[4]
            shapes[w[1], w[2], w[3]] = w[5:]
    bad, known = [], collections.Counter(); explained = {tuple(x['what']): x['why'] for x in c.get('differences', [])}; count = collections.Counter()
    def differ(cell, what, text):
        for k, why in explained.items():
            if re.fullmatch(k[0], cell) and re.fullmatch(k[1], what): known[why] += 1; return
        bad.append(f'{cell}: {what}: {text}')
    for n in lib.tops:
        want = lib.cells[n].directions; m = lib.lef.get(n)
        for v in ('symbol', 'schematic', 'layout', 'abstract', 'functional'):
            if v not in views[n]: differ(n, v, 'missing'); continue
            count[v] += 1
            if v == 'functional': continue
            have = pins[n, v]
            if set(have) != set(want): differ(n, v, f'pins {sorted(set(have) ^ set(want))[:6]}')
            d = [p for p in have if p in want and have[p] != (m['pins'][p]['direction'] if v == 'abstract' else want[p])]
            if d: differ(n, v, f'directions of {d[:6]}')
        if m:
            x = [-m['origin'][0], -m['origin'][1], m['size'][0] - m['origin'][0], m['size'][1] - m['origin'][1]]
            for v in ('layout', 'abstract'):
                if v in views[n] and any(abs(a - b) > 5e-4 for a, b in zip(views[n][v], x)): differ(n, v + ' size', f'{views[n][v]}, LEF {x}')
            e = extent.get(n); over = c.get('overhang')                    # um that wells and implants may reach beyond an outline that comes from the LEF file
            if e and over and not (x[0] - over <= e[0] <= x[0] + over and x[1] - over <= e[1] <= x[1] + over and x[2] - over <= e[2] <= x[2] + over and x[3] - over <= e[3] <= x[3] + over): differ(n, 'layout extent', f'{e}, LEF {x}')
            if set(m['pins']) != set(want): differ(n, 'LEF pins', sorted(set(m['pins']) ^ set(want))[:6])
            d = [p for p in want if p in m['pins'] and m['pins'][p]['direction'] != want[p]]
            if d: differ(n, 'LEF directions', f'{d[:6]}')
            # where the abstract has a pin, the layout has one of this name on the same metal
            for p, q in m['pins'].items():
                metal = {r[0] for r in q['rects']}; lay = [(s.split(':')[0], *map(float, s.split(':')[1:])) for s in shapes.get((n, 'layout', p), [])]
                if lay and not any(a[0] == b[0] and a[1] <= b[3] + 5e-4 and b[1] <= a[3] + 5e-4 and a[2] <= b[4] + 5e-4 and b[2] <= a[4] + 5e-4 for a in lay for b in q['rects']): differ(n, 'pin places', f'{p}: layout {lay[:2]}, LEF {q["rects"][:2]}')
        else: differ(n, 'LEF', 'missing')
        code = read.bits(lib.pins.get(n, {})); supply = {p for p in want if re.match(r'(io)?v(dd|ss)', p, re.I)}
        if set(code) | supply != set(want): differ(n, 'Verilog pins', sorted((set(code) | supply) ^ set(want))[:6])
        d = [p for p in code if p in want and p not in supply and code[p] != want[p]]
        if d: differ(n, 'Verilog directions', f'{d[:6]}')
    print(f'{L}: {len(lib.tops)} cells; views {dict(count)}')
    for w, k in known.items(): print(f'  as explained, {k}: {w}')
    for b in bad[:30]: print('  ', b[:300])
    print(f'{"FAIL" if bad else "PASS"}  {L} pins'); sys.exit(bool(bad))
if __name__ == '__main__': main()
