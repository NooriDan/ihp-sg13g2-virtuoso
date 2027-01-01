#!/usr/bin/env python3
"""What Virtuoso reads to build a library of cells: generate.py <library> <folder>. Reads IHP's netlist, LEF, Verilog and drawings and
names.json of cells/merge.py; writes data.il (symbols, schematics, abstracts, pins), views/ (Verilog), ihp-files/ and cells.json (for the checks)."""
import glob, json, os, re, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, HERE + '/../gen']
import draw, read, sheet, symbols, xschem
from conf import LIB, load, site, skill
from devices import SYMBOLS
def files(ihp, pattern): return sorted(f for p in ([pattern] if isinstance(pattern, str) else pattern) for f in glob.glob(f'{ihp}/{p}'))
def nodes(model): return [n for n in SYMBOLS[model]['nodes'] if n[0] != '=']
class Library:
    """IHP's data of one library under our names: cells (netlist), lef, verilog {module: text}, pins {module: {pin: direction}}"""
    def __init__(self, name, ihp, folder):
        self.name, self.ihp, self.folder = name, ihp, folder; self.conf = load('cells'); self.c = self.conf['library'][name]; self.names = json.load(open(folder + '/names.json'))
        self.cells, self.lef, self.verilog, self.pins, self.origin = {}, {}, {}, {}, {}; self.wire = self.conf['memory']['wire_resistor']
        only = set(self.names)
        for f in files(ihp, self.c['cdl']):
            s = os.path.splitext(os.path.basename(f))[0]; to = self.names.get(s) or (next(iter(self.names.values())) if len(self.names) == 1 and not self.c.get('common_name') else None)
            if to is None: continue
            rule = self.c.get('common_name'); new_name = lambda n: to.get(read.common(n, rule), n)
            for n, c in read.below(read.cdl(open(f).read()), s if rule else None).items():
                new = new_name(n)
                if new in self.cells: continue
                for d in c.devices:
                    if d.cell: d.model = new_name(d.model)
                c.name = new; self.cells[new] = c; self.origin[new] = (f, n)
        for f in files(ihp, self.c['lef']): self.lef.update({n: m for n, m in read.lef(open(f).read()).items() if not self.c.get('common_name') or n in only})
        rule = re.compile(self.c['cells']); self.tops = [n for n in self.cells if rule.search(n)]; self.code = {}
        for f in files(ihp, self.c['verilog']):
            t = open(f).read(); self.pins.update(read.verilog(t)); head = re.match(r'(?s)(\s*//[^\n]*\n|\s*/\*.*?\*/\s*\n)*', t)[0]
            for m in re.finditer(r'(?ms)^[ \t]*(module|primitive)\s+(\w+)\b.*?^[ \t]*end\1\b[^\n]*\n?', t): self.code[m[2]] = (head, m[0], m[1])
        for n in self.tops:                                         # directions: the memories have none in the netlist
            for p in self.cells[n].pins:
                if not self.cells[n].directions.get(p) and n in self.lef: self.cells[n].directions[p] = self.lef[n]['pins'][p]['direction']
        self.trial()
    def trial(self):
        """TRIAL=1: the cells named in `trial` and what they need"""
        if os.environ.get('TRIAL') != '1': return
        keep, todo = set(), list(self.c['trial'])
        while todo:
            n = todo.pop()
            if n not in keep: keep.add(n); todo += [d.model for d in self.cells[n].devices if d.cell]
        self.cells = {n: c for n, c in self.cells.items() if n in keep}; self.tops = [n for n in self.tops if n in keep]
    def symbol(self, n):
        c = self.cells[n]
        if n in self.tops: s = symbols.standard(n, c.directions, self.conf) if n.startswith('sg13g2_') and 'symbols' not in self.c else symbols.pad(n, c.pins, self.conf) if 'symbols' in self.c else symbols.memory(n, buses(c.pins), self.conf)
        elif 'symbols' in self.c: s = from_xschem(open(f'{self.ihp}/{self.c["symbols"]}/{n}.sym').read(), n)
        else: s = symbols.inner(n, buses(c.pins), c.directions)
        have = {b for p in s.pins for b in read.expand(p)}
        if have != set(c.pins): raise SystemExit(f'{n}: the symbol has other pins than the netlist: {sorted(have ^ set(c.pins))}')
        return s
def buses(pins):
    """a list of bits as buses, high bit first, in the order of the netlist"""
    seen = {}
    for p in pins: m = re.fullmatch(r'(.+)<(\d+)>', p); seen.setdefault(m[1] if m else p, []).append(int(m[2]) if m else None)
    return [g for n, b in seen.items() for g in read.groups([n] if b[0] is None else [f'{n}<{i}>' for i in sorted(b, reverse=True)])]
def from_xschem(text, name):
    """IHP's own symbol of a sub-block"""
    pins, lines, arcs, texts = xschem.symbol(text); s = draw.Symbol(); s.pins = pins; s.lines = lines; s.arcs = arcs; ys = [p[1] for l in lines for p in l] + [p[1] for p in pins.values()]; xs = [p[0] for l in lines for p in l] + [p[0] for p in pins.values()]
    for t, x, y, rot, flip, h, _ in texts:
        if '@' not in t: s.texts.append((x, y - h * 0.15, t, 'centerRight' if flip else 'centerLeft', draw.PIN))
    s.named(max(xs) + 0.03, max(ys), max(xs) + 0.03, min(ys)); return s
def box(s):
    p = [p for l in s.lines + s.solid for p in l] + list(s.pins.values()); return (min(x for x, _ in p), min(y for _, y in p), max(x for x, _ in p), max(y for _, y in p))
def main():
    name, folder = sys.argv[1:3]; ihp = site('IHP'); lib = Library(name, ihp, folder); shape = {n: lib.symbol(n) for n in lib.cells}; kit, sym = {}, {}; num = lambda v: round(v, 5) + 0.0
    def kit_pins(model):                                            # the pins of a device of SG13G2, in units of Xschem
        if model not in kit:
            to = SYMBOLS[model].get('pins', {}); kit[model] = xschem.symbol(open(f'{ihp}/ihp-sg13g2/libs.tech/xschem/sg13g2_pr/{model}.sym').read(), lambda n: to.get(n, n))
        return kit[model][0]
    unit = lambda pins: {p: (round(x / xschem.S, 3), round(-y / xschem.S, 3)) for p, (x, y) in pins.items()}
    library_of = lambda m: None if m in lib.cells or m == lib.wire else LIB; nodes_of = lambda m: lib.cells[m].pins if m in lib.cells else ['PLUS', 'MINUS'] if m == lib.wire else nodes(m)
    def symbol_of(m):
        if m in shape: return shape[m].pins, box(shape[m])
        if m == lib.wire: p = dict(PLUS=(0.0, 0.1875), MINUS=(0.0, -0.1875))
        else: p = kit_pins(m)
        xs, ys = [x for x, _ in p.values()], [y for _, y in p.values()]; return p, (min(xs), min(ys), max(xs), max(ys))
    drawn, stubbed = [], []; expect = {}
    with open(folder + '/data.il', 'w') as out:
        w = lambda f, *a: out.write(f'{f}({" ".join(chr(39) + skill(x) if isinstance(x, (list, tuple, dict)) else skill(x) for x in a)})\n'); pt = lambda p: [num(p[0]), num(p[1])]
        if any(d.model == lib.wire for c in lib.cells.values() for d in c.devices): out.write(f'sgcWire("{lib.wire}")\n')
        for n, s in shape.items():
            c = lib.cells[n]; way = lambda p: c.directions.get(read.expand(p)[0]) or 'inputOutput'
            w('sgcSymbol', n, [[p, pt(q), way(p)] for p, q in s.pins.items()], [[pt(p) for p in l] for l in s.lines], [[num(v) for v in a] for a in s.arcs], [[pt(p) for p in l] for l in s.solid],
              [[pt(t[:2]), t[2], t[3], t[4]] for t in s.texts], [pt(s.instance), pt(s.cell)], n.removeprefix('sg13g2_'), c.pins if all('<' not in p for p in c.pins) else [])
        for n, c in lib.cells.items():
            sh = None; source = lib.c.get('drawing_of', {}).get(n, n)
            if 'drawings' in lib.c: sh = sheet.drawing(open(f'{ihp}/{lib.c["drawings"]}/{source}.sch').read(), c, lambda m: unit(xschem.symbol(open(f'{ihp}/{lib.c["symbols"]}/{m}.sym').read())[0] if m in lib.cells else kit_pins(m)), nodes_of, library_of)
            (drawn if sh else stubbed).append(n); sh = sh or sheet.stubs(c, symbol_of, library_of, nodes_of)
            w('sgcSchematic', n, [[l or name, m, i, pt((x, y)), o, [[k, v] for k, v in p.items()]] for l, m, i, x, y, o, p in sh.instances], [[pt(a), pt(b)] for a, b in sh.wires],
              [[i, pt((x, y)), t, j, o] for i, x, y, t, j, o in sh.labels], [[p, k, pt((x, y)), o] for p, k, x, y, o in sh.pins])
        for n in lib.tops:
            if n in lib.lef: m = lib.lef[n]; w('sgcOutline', n, m['size'], m['origin']); w('sgcAbstract', n, m['size'], m['origin'], m['kind'].lower().split(), m['symmetry'], m['site'], [[p, q['direction'], q['use'], q['rects']] for p, q in m['pins'].items()], m['obs'])
        for n, c in lib.cells.items(): w('sgcPins', n, [[p, c.directions.get(p) or 'inputOutput'] for p in c.pins])
        w('sgcInternal', [n for n in lib.cells if n not in lib.tops])
    shutil.rmtree(folder + '/views', ignore_errors=True); behaviour = []
    for n in lib.tops:
        if n not in lib.code: continue
        head, text, _ = lib.code[n]; need, todo = [], [n]           # the module and, each guarded, what it calls: user-defined primitives and the cores of the memories
        while todo:
            t = lib.code[todo.pop()][1]
            for x in re.findall(r'(?m)^\s*(\w+)\s*(?:#\s*\(.*?\)\s*)?(?:\w+\s*)?\(', t) + re.findall(r'(?m)^\s*(\w+)\s*#\s*\($', t):
                if x in lib.code and x != n and x not in need: need.append(x); todo.append(x)
        d = f'{folder}/views/{n}/functional'; os.makedirs(d); open(d + '/master.tag', 'w').write('-- Master.tag File, Rev:1.0\nverilog.v')
        guard = lambda x: f'`ifndef {x}_defined\n`define {x}_defined\n{lib.code[x][1]}`endif\n'
        open(d + '/verilog.v', 'w').write(head + f'// From the IHP Open PDK, unchanged; what the cell calls follows below it.\n`timescale 1ns/10ps\n`celldefine\n{text}`endcelldefine\n' + ''.join(guard(x) for x in reversed(need))); behaviour.append(n)
    shutil.rmtree(folder + '/ihp-files', ignore_errors=True); count = {}
    for kind, pattern in lib.c['files'].items():
        os.makedirs(f'{folder}/ihp-files/{kind}'); got = files(ihp, pattern); count[kind] = len(got); [shutil.copy(f, f'{folder}/ihp-files/{kind}/') for f in got]
    json.dump(dict(tops=lib.tops, cells=list(lib.cells), drawn=drawn, stubbed=stubbed, functional=behaviour, files=count, origin={n: o for n, o in lib.origin.items() if n in lib.cells}), open(folder + '/cells.json', 'w'), indent=1)
    print(f'{name}: {len(lib.tops)} cells and {len(lib.cells) - len(lib.tops)} sub-blocks; schematics: {len(drawn)} from IHP\'s drawings, {len(stubbed)} from the netlist; {len(behaviour)} with Verilog; files {count}')
if __name__ == '__main__': main()
