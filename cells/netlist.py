#!/usr/bin/env python3
"""make cells-netlist: the netlist that Virtuoso writes from every schematic against IHP's CDL file: the same devices and blocks, the same sizes,
the same connections. Internal nets may have other names; pins, devices and blocks may not. netlist.py <library>"""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, HERE + '/../gen']
import read, sheet, xschem
from conf import load, site
from generate import Library, nodes
PLACES = 7                                                          # digits that have to agree
def sizes(d):
    p = dict(d.params)
    if d.model in ('ptap1', 'ntap1'): side = float(sheet.size(d)['w'][:-1]) * 1e-6 if 'A' in p else 0; p = dict(A=side * side, P=4 * side)
    p = {k: p[k] for k in ('w', 'l', 'ng', 'm', 'b', 'A', 'P') if k in p and p[k] != (0 if k == 'b' else 1 if k in ('m', 'ng') else None)}
    return tuple(sorted((k, float(f'{v:.{PLACES}g}')) for k, v in p.items()))
def graph(cell, cells, tap=True):
    """{device: (model with its sizes, [(role, net)])}"""
    out = {}
    for d in cell.devices:
        if d.cell: out[d.name] = (d.model, list(zip(cells[d.model].pins, d.nets)))
        else: pins = nodes(d.model) if d.model != 'lvsres' else ['PLUS', 'MINUS']; out[d.name] = (d.model + str(sizes(d)), sheet.roles(d, pins))
    return out
def plain(name): return re.sub(r'^[XMRDQC](?=[A-Za-z])', '', name.replace('\\', ''))
def main():
    L = sys.argv[1]; W = site('WORK'); lib = Library(L, site('IHP'), f'{W}/gen/cells/{L}'); got = read.cdl(open(f'{W}/run/cells/check/{L}/all.cdl').read()); bad = []; n = dict(devices=0, blocks=0)
    for name, c in lib.cells.items():
        if name not in got:
            if name in lib.tops or any(d.model == name for o in lib.cells.values() for d in o.devices): bad.append(f'{name}: no netlist')
            continue
        g = got[name]
        if set(g.pins) != set(c.pins): bad.append(f'{name}: pins {sorted(set(g.pins) ^ set(c.pins))}'); continue
        if [x for x in c.pins if c.directions.get(x) and g.directions[x] != c.directions[x]]: bad.append(f'{name}: directions of pins')
        if sorted(map(plain, (d.name for d in g.devices))) != sorted(map(plain, (d.name for d in c.devices))): bad.append(f'{name}: names of devices {sorted(set(map(plain, (d.name for d in g.devices))) ^ set(map(plain, (d.name for d in c.devices))))[:6]}')
        if not xschem.match(graph(g, got), graph(c, lib.cells), set(c.pins) | {'sub!'}): bad.append(f'{name}: devices, sizes or connections differ')
        for d in c.devices: n['blocks' if d.cell else 'devices'] += 1
    print(f'{L}: {len(lib.cells) - len({b.split(":")[0] for b in bad})} of {len(lib.cells)} schematics give IHP\'s netlist ({n["devices"]} devices, {n["blocks"]} blocks; w, l, ng, m, b, A and P to {PLACES} digits)')
    for b in bad[:30]: print('  ', b[:300])
    print(f'{"FAIL" if bad else "PASS"}  {L} netlists'); sys.exit(bool(bad))
if __name__ == '__main__': main()
