"""IHP's Xschem files: symbols, and schematics turned into the instances, wires and labels of a drawing in Virtuoso. The drawing comes from the
Xschem file, the names and the sizes from IHP's CDL netlist: match() finds which device of the drawing is which line of the netlist."""
import collections, re
S = 0.00625                                  # 10 units of Xschem = 1/16 inch, the same scale as the symbols of the library SG13G2
ORIENT = {(0, 0): 'R0', (1, 0): 'R270', (2, 0): 'R180', (3, 0): 'R90', (0, 1): 'MY', (1, 1): 'MXR90', (2, 1): 'MX', (3, 1): 'MYR90'}
def turn(x, y, rot, flip):
    if flip: x = -x
    return [(x, y), (-y, x), (-x, -y), (y, -x)][rot]
def symbol(text, rename=lambda n: n):
    """{pin: (x, y)}, [line], [arc], [text] of a .sym file, in inch, y upwards"""
    text = re.sub(r'(?ms)^[vGKVSFE] \{.*?^\}|^[GKVSFE] \{\}', '', text); text = re.sub(r'\{([^{}]*)\}', lambda m: '{' + m[1].replace('\n', ' ') + '}', text); pins, lines, arcs, texts = {}, [], [], []
    at = lambda x, y: (float(x) * S, -float(y) * S)
    for l in text.split('\n'):
        w = l.split()
        if not w: continue
        if w[0] == 'B' and w[1] == '5': pins[rename(re.search(r'name=([^\s}]+)', l)[1])] = at((float(w[2]) + float(w[4])) / 2, (float(w[3]) + float(w[5])) / 2)
        elif w[0] == 'L': lines.append([at(w[2], w[3]), at(w[4], w[5])])
        elif w[0] == 'B': (a, b), (c, d) = at(w[2], w[3]), at(w[4], w[5]); lines.append([(a, b), (c, b), (c, d), (a, d), (a, b)])
        elif w[0] == 'P': n = int(w[2]); lines.append([at(w[3 + 2 * i], w[4 + 2 * i]) for i in range(n)])
        elif w[0] == 'A': arcs.append((*at(w[2], w[3]), float(w[4]) * S, float(w[5]), float(w[6])))
        elif w[0] == 'T':
            m = re.match(r'T \{(.*?)\} (\S+) (\S+) (\d) (\d) (\S+) (\S+) ?(.*)', l)
            if m: texts.append((m[1], *at(m[2], m[3]), int(m[4]), int(m[5]), float(m[6]), m[8]))
    return pins, lines, arcs, texts
class Instance:
    def __init__(self, symbol, name, x, y, rot, flip, params): self.symbol, self.name, self.x, self.y, self.rot, self.flip, self.params = symbol, name, x, y, rot, flip, params
class Drawing:
    """wires: [((x1, y1), (x2, y2))], instances, pins: [(kind, x, y, rot, flip, name)], labels: [(x, y, net)]; in the units of the file, y downwards"""
    def __init__(self, text):
        self.wires, self.instances, self.pins, self.labels = [], [], [], []
        for m in re.finditer(r'(?m)^N (\S+) (\S+) (\S+) (\S+) \{', text):
            a = [float(v) for v in m.groups()]
            if a[:2] != a[2:]: self.wires.append(((a[0], a[1]), (a[2], a[3])))
        for m in re.finditer(r'(?m)^C \{([^}]*)\} (\S+) (\S+) (\d) (\d) \{([^}]*)\}', text):
            kind = m[1].split('/')[-1].removesuffix('.sym'); x, y, rot, flip = float(m[2]), float(m[3]), int(m[4]), int(m[5]); a = dict(re.findall(r'(\w+)=("[^"]*"|\S+)', m[6]))
            if kind in ('ipin', 'opin', 'iopin'): self.pins.append((kind, x, y, rot, flip, a['lab']))
            elif kind in ('lab_wire', 'lab_pin'): self.labels.append((x, y, a['lab']))
            elif kind.startswith('title') or kind == 'noconn': pass
            else: self.instances.append(Instance(kind, a['name'], x, y, rot, flip, a))
def on(p, wire):
    (a, b), (c, d) = wire; x, y = p; return (c - a) * (y - b) == (d - b) * (x - a) and min(a, c) <= x <= max(a, c) and min(b, d) <= y <= max(b, d)
def connect(drawing, pins_of):
    """the nets: joins what touches. pins_of(symbol) -> {pin: (x, y)} in units of the file. Returns place(point) -> net number, {net number: names}"""
    parent = {}
    def root(a):
        parent.setdefault(a, a)
        while parent[a] != a: parent[a] = parent[parent[a]]; a = parent[a]
        return a
    points = {p for w in drawing.wires for p in w} | {(x, y) for _, x, y, *_ in drawing.pins} | {(x, y) for x, y, _ in drawing.labels}
    for i in drawing.instances:
        for x, y in pins_of(i.symbol).values(): dx, dy = turn(x, y, i.rot, i.flip); points.add((i.x + dx, i.y + dy))
    for w in drawing.wires:
        for p in points:
            if on(p, w): parent[root(p)] = root(w[0])
    first = {}
    for x, y, name in drawing.labels + [(x, y, n) for _, x, y, _, _, n in drawing.pins]: parent[root((x, y))] = root(first.setdefault(name, (x, y)))
    names = collections.defaultdict(set)
    for x, y, name in drawing.labels + [(x, y, n) for _, x, y, _, _, n in drawing.pins]: names[root((x, y))].add(name)
    return root, names, points
def copies(name):
    """'N0[1:172]' -> ['N0<1>', ...]: an array of instances"""
    m = re.fullmatch(r'(\w+)[<\[](\d+):(\d+)[>\]]', name); return [f'{m[1]}<{i}>' for i in range(int(m[2]), int(m[3]) + 1)] if m else [name]
def match(mine, theirs, fixed):
    """mine, theirs: {device: (model, [(role, net)])}; fixed: names of nets that are the same on both sides. Returns {device of mine: device of theirs}, {net: net};
    None when the circuits differ. Nets and devices are sorted by what hangs on them until nothing changes; equal ones are then paired one by one."""
    def colours(part, nets, seed):
        n = {x: seed.get(x, 0) for x in nets}; d = {}
        for _ in range(len(part) + len(nets)):
            d = {k: hash((m, tuple(sorted((r, n[x]) for r, x in c)), seed.get(('device', k), 0))) for k, (m, c) in part.items()}; hang = collections.defaultdict(list)
            for k, (m, c) in part.items():
                for r, x in c: hang[x].append((d[k], r))
            new = {x: hash((n[x], tuple(sorted(hang[x])))) for x in nets}; same = len(set(new.values())) == len(set(n.values())); n = new
            if same: break
        return n, d
    nets = [{x for _, c in p.values() for _, x in c} for p in (mine, theirs)]; seeds = [{x: hash(x) for x in s if x in fixed} for s in nets]
    while True:
        (na, da), (nb, db) = (colours(p, n, s) for p, n, s in zip((mine, theirs), nets, seeds))
        if sorted(da.values()) != sorted(db.values()) or sorted(na.values()) != sorted(nb.values()): return None
        twice = [c for c, k in collections.Counter(da.values()).items() if k > 1]
        if not twice: break
        a, b = sorted(k for k in da if da[k] == twice[0])[0], sorted(k for k in db if db[k] == twice[0])[0]; seeds[0]['device', a] = seeds[1]['device', b] = len(seeds[0]) + 1
    back = {c: k for k, c in db.items()}; devices = {k: back[c] for k, c in da.items()}; groups = collections.defaultdict(list)
    for x, c in nb.items(): groups[c].append(x)
    net = {}
    for x, c in na.items(): net[x] = groups[c].pop(0)                # nets that still look alike hang on the two ends of symmetric devices only
    for k, (_, c) in mine.items():
        if sorted((r, net[x]) for r, x in c) != sorted(theirs[devices[k]][1]): return None
    return devices, net
