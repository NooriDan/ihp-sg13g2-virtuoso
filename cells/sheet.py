"""The schematics: drawing() turns one of IHP's Xschem files into instances, wires, labels and pins; stubs() draws a netlist without a drawing as
instances whose pins carry short wires with the names of their nets. Both return a Sheet, in inch. Nothing here knows Virtuoso."""
import re
import xschem
from read import groups
GRID = 0.0625; MOS = re.compile(r'_[np]mos$')
class Sheet:
    """instances: (library, cell, name, x, y, orientation, parameters); wires: ((x1, y1), (x2, y2)); labels: (index of the wire, x, y, text, justify,
    orientation); pins: (name, kind, x, y, orientation); library None = this library"""
    def __init__(self): self.instances, self.wires, self.labels, self.pins = [], [], [], []
def value(v): return f'{v * 1e6:.9g}u'
def size(device):
    """the parameters of a device of SG13G2, from those in IHP's netlist"""
    p = device.params
    if device.model in ('ptap1', 'ntap1'):                     # the netlist gives area and perimeter, of a square in every case
        side = p.get('P', p.get('Perim')) / 4; side = side / 1e6 if side > 1e-2 else side        # one line lacks the unit
        if abs(side * side / p['A'] - 1) > 0.01: raise SystemExit(f'{device.name}: a tap that is no square: {p}')
        return dict(w=value(side), l=value(side))
    out = {k: value(p[k]) for k in ('w', 'l') if k in p}; out.update({k: f'{p[k]:g}' for k in ('ng', 'm', 'b') if k in p}); return out
def instance_name(name):
    """IHP's netlist puts the letter of the device before the name, as Virtuoso does when it writes one: MN0 is the instance N0"""
    return name[1:] if re.match(r'[A-Za-z]', name[1:]) else name
def roles(device, pins):
    return [('DS' if MOS.search(device.model) and p in 'DS' else p, n) for p, n in zip(pins, device.nets)]
def drawing(text, cell, pins_of, nodes_of, library_of):
    """pins_of(symbol) -> {pin: (x, y)} in units of Xschem; nodes_of(model) -> its pins in the order of the netlist"""
    d = xschem.Drawing(text); root, names, points = xschem.connect(d, pins_of); net = lambda p: sorted(names[root(p)])[0] if root(p) in names else str(root(p)); mine, home = {}, {}
    for i in d.instances:
        con = [(p, net((i.x + dx, i.y + dy))) for p, (x, y) in pins_of(i.symbol).items() for dx, dy in [xschem.turn(x, y, i.rot, i.flip)]]
        if MOS.search(i.symbol): con = [('DS' if p in 'DS' else p, n) for p, n in con]
        for k in xschem.copies(i.name): mine[k] = (i.symbol, con); home[k] = i
    theirs = {v.name: v for v in cell.devices}
    found = xschem.match(mine, {n: (v.model, roles(v, nodes_of(v.model))) for n, v in theirs.items()}, set(cell.pins) | {'sub!'})
    if not found: return None
    pairs, nets = found; s = Sheet(); at = lambda x, y: (round(x * xschem.S, 5), round(-y * xschem.S, 5)); of = {}
    for k, i in home.items(): of.setdefault(id(i), (i, []))[1].append(pairs[k])
    for i, members in of.values():
        sizes = {tuple(size(theirs[m]).items()) for m in members}
        if len(sizes) > 1: return None
        name = groups(sorted((instance_name(m) for m in members), key=lambda n: [int(w) if w.isdigit() else w for w in re.split(r'(\d+)', n)]))
        s.instances.append((library_of(i.symbol), i.symbol, name[0] if len(name) == 1 else i.name.replace('[', '<').replace(']', '>'), *at(i.x, i.y), xschem.ORIENT[i.rot, i.flip], dict(sizes.pop())))
    seen = set()
    for w in d.wires:
        cuts = sorted(p for p in points if xschem.on(p, w))
        for a, b in zip(cuts, cuts[1:]):
            if (a, b) not in seen: seen.add((a, b)); s.wires.append((at(*a), at(*b)))
    ends = {p: i for i, w in reversed(list(enumerate(s.wires))) for p in w}
    for x, y, name in d.labels:
        p = at(x, y)
        if p not in ends: ends[p] = len(s.wires); s.wires.append((p, (p[0], round(p[1] - GRID, 5))))       # a label on a pin needs a wire to sit on
        s.labels.append((ends[p], *p, nets.get(name, name), 'lowerLeft', 'R0'))
    kinds = dict(input='ipin', output='opin')
    for kind, x, y, rot, flip, name in d.pins: s.pins.append((name, kinds.get(cell.directions[name], 'iopin'), *at(x, y), xschem.ORIENT[rot, flip]))
    left = min([p[0] for w in s.wires for p in w] + [i[3] for i in s.instances] + [0.0]) - 0.75; top = max([p[1] for w in s.wires for p in w] + [0.0])
    for i, name in enumerate(n for n in cell.pins if n not in {p[0] for p in s.pins}):                     # IHP's drawings name the supplies with labels only
        y = round(top - 0.25 * i, 5); x = round(round(left / GRID) * GRID, 5); s.pins.append((name, 'iopin', x, y, 'R180')); s.labels.append((len(s.wires), x + 0.05, y, name, 'lowerLeft', 'R0')); s.wires.append(((x, y), (x + 0.375, y)))
    return s
def repeat(nets):
    """the name of a bundle: runs become buses, a net that repeats gets <*n>"""
    out = []
    for g in groups(nets):
        if out and out[-1][0] == g: out[-1][1] += 1
        else: out.append([g, 1])
    return ','.join(g if n == 1 else f'<*{n}>{g}' for g, n in out)
def stubs(cell, symbol_of, library_of, nodes_of, longest=72, width=22.0):
    """symbol_of(model) -> {pin or bus: (x, y)}, box (x1, y1, x2, y2)"""
    from read import expand
    s = Sheet(); runs = []
    for d in cell.devices:
        m = re.fullmatch(r'(.+)<(\d+)>', d.name); last = runs[-1] if runs else None
        if last and m and last[0].model == d.model and last[0].params == d.params and (k := re.fullmatch(r'(.+)<(\d+)>', last[-1].name)) and k[1] == m[1] and abs(int(k[2]) - int(m[2])) == 1 \
           and (len(last) < 2 or int(m[2]) - int(k[2]) == int(k[2]) - int(re.search(r'<(\d+)>$', last[-2].name)[1])): last.append(d)
        else: runs.append([d])
    def texts(run):
        pins, _ = symbol_of(run[0].model); out = {}
        for p in pins:
            each = [[net[b] for b in expand(p)] for d in run for net in [dict(zip(nodes_of(d.model), d.nets))]]
            out[p] = repeat(each[0] if all(e == each[0] for e in each) else [n for e in each for n in e])
        return out
    items = []
    for run in runs:
        t = texts(run)
        if len(run) > 1 and max(map(len, t.values())) > longest: items += [([d], texts([d])) for d in run]
        else: items.append((run, t))
    x = y = 0.0; low = 0.0; snap = lambda v: round(round(v / GRID) * GRID, 5); em = 0.055               # inch, the width of a letter
    order = sorted(cell.pins, key=lambda n: [int(w) if w.isdigit() else w for w in re.split(r'(\d+)', n)]); order.sort(key=lambda n: (re.sub(r'<\d+>$', '', n), -int((re.search(r'<(\d+)>$', n) or [0, 0])[1]))); k = 0
    for name in groups(order):
        kind = {'input': 'ipin', 'output': 'opin'}.get(cell.directions.get(name.split('<')[0]) or cell.directions.get(expand(name)[0]), 'iopin'); py = snap(-0.25 * k); k += 1
        s.pins.append((name, kind, 0.0, py, 'R0' if kind == 'ipin' else 'R180')); s.labels.append((len(s.wires), 0.05, py, name, 'lowerLeft', 'R0')); s.wires.append(((0.0, py), (0.375, py)))
    start = snap(1.25 + em * max([len(g) for g in groups(order)] + [1])); x = start
    for run, t in items:
        d = run[0]; pins, (x1, y1, x2, y2) = symbol_of(d.model); side = {}
        for p, (px, py) in pins.items(): side[p] = 'l' if px <= x1 + 1e-6 and py not in (y1, y2) else 'r' if px >= x2 - 1e-6 and py not in (y1, y2) else 't' if py >= y2 - 1e-6 else 'b' if py <= y1 + 1e-6 else 'r' if px > (x1 + x2) / 2 else 'l'
        room = {k: max([em * len(t[p]) for p in pins if side[p] == k] + [0.0]) + 0.2 for k in 'lrtb'}; room['r'] = max(room['r'], em * len(d.model) * bool(d.cell)); total = room['l'] + room['r'] + x2 - x1 + 0.35
        if x > start and x + total > width: x, y, low = start, low - 0.25, 0.0 + low - 0.25
        if x == start: row_top = y
        height = room['t'] + room['b'] + y2 - y1 + 0.25; ox, oy = snap(x + room['l'] - x1), snap(row_top - room['t'] - y2); low = min(low, row_top - height); x += total
        name = groups([instance_name(r.name) for r in run])
        s.instances.append((library_of(d.model), d.model, name[0], ox, oy, 'R0', {} if d.cell else size(d)))
        for p, (px, py) in pins.items():
            dx, dy, just, turn = dict(l=(-1, 0, 'lowerRight', 'R0'), r=(1, 0, 'lowerLeft', 'R0'), t=(0, 1, 'lowerLeft', 'R90'), b=(0, -1, 'lowerRight', 'R90'))[side[p]]
            a = (round(ox + px, 5), round(oy + py, 5)); b = (round(a[0] + dx * 0.125, 5), round(a[1] + dy * 0.125, 5)); s.labels.append((len(s.wires), *b, t[p], just, turn)); s.wires.append((a, b))
    return s
