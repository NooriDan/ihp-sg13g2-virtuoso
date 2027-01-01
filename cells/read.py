"""Readers for IHP's files of the cell libraries: CDL, LEF, Verilog and Liberty. Nothing here knows Virtuoso."""
import re
UNIT = dict(f=1e-15, p=1e-12, n=1e-9, u=1e-6, m=1e-3, k=1e3, K=1e3)
def number(text):
    """'1.12u' -> 1.12e-06; a text that is no number stays"""
    m = re.fullmatch(r'([-+]?[\d.]+(?:[eE][-+]?\d+)?)([fpnumkK]?)', text)
    return float(m[1]) * UNIT.get(m[2], 1) if m else text
class Device:
    """one line of a subcircuit: name, model (or the called cell), nets in the order of the line, parameters as numbers"""
    def __init__(self, name, model, nets, params, cell): self.name, self.model, self.nets, self.params, self.cell = name, model, nets, params, cell
def device(line):
    words = line.split(); name, rest = words[0], words[1:]; params = {k: number(v) for k, v in (w.split('=', 1) for w in rest if '=' in w and w[0] != '$')}
    plain = [w for w in rest if '=' not in w and w[0] != '$']
    if '/' in plain: i = plain.index('/'); return Device(name, plain[i + 1], plain[:i], params, True)
    model = re.search(r'\$\[(\w+)\]', line)
    if model: return Device(name, model[1], plain[:2] + re.findall(r'\$SUB=(\S+)', line), params, False)       # R1 a b 5.2K $SUB=sub! $[rppd]
    return Device(name, plain[-1], plain[:-1], params, name[0] in 'xX' and not params)
class Cell:
    """a subcircuit: pins in the order of the netlist, direction of each (input, output, inputOutput; None = not given), devices"""
    def __init__(self, name, pins, directions, devices): self.name, self.pins, self.directions, self.devices = name, pins, directions, devices
WAY = dict(I='input', O='output', B='inputOutput')
def cdl(text):
    """{name: Cell} in the order of the file"""
    cells = {}
    for m in re.finditer(r'(?ms)^\.SUBCKT (\S+)([^\n]*)\n(.*?)^\.ENDS', re.sub(r'\n\+', ' ', text)):
        info = dict(w.rsplit(':', 1) for l in re.findall(r'(?m)^\*\.PININFO (.*)$', m[3]) for w in l.split()); pins = m[2].split()
        cells[m[1]] = Cell(m[1], pins, {p: WAY.get(info.get(p)) for p in pins}, [device(l) for l in m[3].split('\n') if l.strip() and l[0] not in '*.'])
    return cells
USE = dict(INPUT='input', OUTPUT='output', INOUT='inputOutput')
def angle(name): return name.replace('[', '<').replace(']', '>')         # bus bits: LEF and Verilog write [3], CDL and Virtuoso <3>
def lef(text):
    """{macro: dict(size, origin, class, symmetry, site, pins: {name: dict(direction, use, shape, rects: [(layer, x1, y1, x2, y2)])}, obs: [(layer, ...)])}"""
    macros = {}
    for m in re.finditer(r'(?ms)^MACRO (\S+)\s*\n(.*?)^END \1\b', text):
        one = lambda pattern, default='': (re.search(pattern, m[2]) or [0, default])[1].strip()
        size = [float(v) for v in re.search(r'\bSIZE\s+([\d.]+)\s+BY\s+([\d.]+)', m[2]).groups()]; pins = {}
        origin = [float(v) for v in re.search(r'\bORIGIN\s+(\S+)\s+([^\s;]+)', m[2]).groups()]
        def rects(part):
            layer, found = None, []
            for w in re.finditer(r'\bLAYER\s+(\S+)|\bRECT\s+(\S+)\s+(\S+)\s+(\S+)\s+([^\s;]+)|\bPOLYGON\b', re.sub(r'(?m)^\s*ANTENNA.*$', '', part)):
                if w[0] == 'POLYGON': raise SystemExit(f'{m[1]}: a polygon in the LEF file, which this reader does not handle')
                if w[1]: layer = w[1]
                else: found.append((layer, *(float(v) for v in w.groups()[1:])))
            return found
        for p in re.finditer(r'(?ms)^\s*PIN (\S+)\s*\n(.*?)^\s*END \1\s*$', m[2]):
            use = re.search(r'\bUSE\s+(\w+)', p[2]); shape = re.search(r'\bSHAPE\s+(\w+)', p[2])
            pins[angle(p[1])] = dict(direction=USE[re.search(r'\bDIRECTION\s+(\w+)', p[2])[1]], use=(use[1] if use else 'SIGNAL').lower(), shape=shape[1].lower() if shape else '', rects=rects(p[2]))
        obs = re.search(r'(?ms)^\s*OBS\b(.*?)^\s*END\b', m[2])
        macros[m[1]] = dict(size=size, origin=origin, kind=one(r'\bCLASS\s+([^;]+);'), symmetry=one(r'\bSYMMETRY\s+([^;]+);'), site=one(r'\bSITE\s+(\w+)'), pins=pins, obs=rects(obs[1]) if obs else [])
    return macros
def verilog(text):
    """{module: {pin: (direction, width)}}, with the power pins that stand behind USE_POWER_PINS"""
    modules = {}; text = re.sub(r'//[^\n]*|(?s:/\*.*?\*/)', '', text)
    for m in re.finditer(r'(?ms)^\s*module\s+(\w+)\b(.*?)^\s*endmodule', text):
        pins = {}; body = re.split(r'\b(?:specify|task|function)\b', m[2])[0]
        for d, hi, lo, names in re.findall(r'\b(input|output|inout)\s+(?:wire\s+|reg\s+)?(?:\[\s*(\w+)\s*:\s*(\w+)\s*\]\s*)?([^;]*?)(?:;|\)\s*;)', body):
            for n in re.findall(r'\w+', re.sub(r'\b(?:input|output|inout)\b.*', '', names, flags=re.S)):
                pins[n] = (USE[d.upper()], abs(int(hi) - int(lo)) + 1 if hi and hi.isdigit() and lo.isdigit() else 0)
        modules[m[1]] = pins
    return modules
def bits(pins):
    """{'A': ('input', 2)} -> {'A<1>': 'input', 'A<0>': 'input'}"""
    return {(f'{n}<{i}>' if w else n): d for n, (d, w) in pins.items() for i in range((w or 1) - 1, -1, -1)}
def groups(nets):
    """a list of net names in the notation of Virtuoso: a<3>, a<2>, b -> ['a<3:2>', 'b']; runs of one name that count down or up by one become a bus"""
    runs = []
    for n in nets:
        m = re.fullmatch(r'(.+)<(\d+)>', n); last = runs[-1] if runs else None
        if m and last and last[0] == m[1] and last[1] and abs(int(m[2]) - last[1][-1]) == 1 and (len(last[1]) < 2 or last[1][1] - last[1][0] == int(m[2]) - last[1][-1]): last[1].append(int(m[2]))
        else: runs.append((m[1], [int(m[2])]) if m else (n, None))
    return [n if b is None else f'{n}<{b[0]}>' if len(b) == 1 else f'{n}<{b[0]}:{b[-1]}>' for n, b in runs]
def expand(name):
    """'a<3:2>' -> ['a<3>', 'a<2>']"""
    m = re.fullmatch(r'(.+)<(\d+):(\d+)>', name)
    if not m: return [name]
    a, b = int(m[2]), int(m[3]); return [f'{m[1]}<{i}>' for i in (range(a, b - 1, -1) if a >= b else range(a, b + 1))]
def below(cells, top):
    """the cells of a netlist that the cell `top` uses, with it; all when top is None"""
    if top is None: return cells
    keep, todo = set(), [top]
    while todo:
        n = todo.pop()
        if n not in keep: keep.add(n); todo += [d.model for d in cells[n].devices if d.cell]
    return {n: c for n, c in cells.items() if n in keep}
def common(name, rule):
    """the name without the part that says which memory it is in"""
    return re.sub(rule[0], rule[1], name) if rule else name
def short(text, model):
    """the netlist with the devices of this model replaced by a connection. Two pins of a block that are joined so become one pin, and the nets outside are joined as well"""
    cells = cdl(text); done = {}
    def work(name):
        if name in done: return done[name]
        c = cells[name]; parent = {}
        def root(n):
            while parent.get(n, n) != n: n = parent[n]
            return n
        def join(a, b):
            a, b = sorted((root(a), root(b)), key=lambda n: (n not in c.pins, n))      # the name of a pin stays
            if a != b: parent[b] = a
        for d in c.devices:
            if d.model == model: join(*d.nets)
            elif d.cell:
                first = {}
                for p, n in zip(cells[d.model].pins, d.nets): join(first.setdefault(work(d.model)[p], n), n)
        done[name] = {p: root(p) for p in c.pins}; c.root = root; return done[name]
    for n in cells: work(n)
    out = []
    for n, c in cells.items():
        keep = lambda of, nets: [x for p, x in zip(cells[of].pins, nets) if done[of][p] == p]
        out.append(f'.SUBCKT {n} {" ".join(keep(n, c.pins))}')
        for d in c.devices:
            if d.model == model: continue
            nets = [c.root(x) for x in d.nets]; out.append(f'{d.name} {" ".join(keep(d.model, nets))} / {d.model}' if d.cell else f'{d.name} {" ".join(nets)} {d.model} {" ".join(f"{k}={v:.9g}" for k, v in d.params.items())}')
        out.append('.ENDS')
    return '\n'.join(out) + '\n'
def count(cells, name):
    """how many devices a cell of a netlist holds, with those of its blocks"""
    return sum(count(cells, d.model) if d.cell else 1 for d in cells[name].devices)
