"""The symbols: textbook shapes for the gates, boxes for registers, pads and memories. Every function returns a Symbol; nothing here knows
Virtuoso. Lengths in inch. Inputs stand left on a pitch of 1/4, outputs right, supplies on top and at the bottom, all pins on the grid of 1/16."""
import math, re
GRID, PITCH, X0, LEAD, DOT = 0.0625, 0.25, 0.1875, 0.125, 0.0625                        # X0: left edge of a body; DOT: diameter of a bubble
NAME, PIN = 0.0625, 0.05                                                              # text heights
SUPPLY_TOP, SUPPLY_BOTTOM = re.compile(r'(io)?vdd|VDD.*|supply|NW$', re.I), re.compile(r'(io)?vss|VSS.*|PW$', re.I)
class Symbol:
    """pins: {name: (x, y)}; lines: lists of points; arcs: (x, y, radius, start, angle) in degrees; solid: polygons; texts: (x, y, text, place, height)"""
    def __init__(self): self.pins, self.lines, self.arcs, self.solid, self.texts, self.instance, self.cell = {}, [], [], [], [], None, None
    def line(self, *points): self.lines.append(list(points))
    def box(self, x1, y1, x2, y2): self.line((x1, y1), (x2, y1), (x2, y2), (x1, y2), (x1, y1))
    def circle(self, x, y, d): self.arcs.append((x, y, d / 2, 0, 360))
    def text(self, x, y, text, place='centerLeft', height=PIN): self.texts.append((x, y, text, place, height))
    def pin(self, name, x, y, *path):
        """a pin and its lead to the body"""
        self.pins[name] = (x, y)
        if path: self.line((x, y), *path)
    def supplies(self, x, top, bottom, reach, names=('VDD', 'VSS')):
        """supply pins at x above and below a body; the name of the instance stands right of the upper one, that of the cell right of the lower one"""
        self.pin(names[0], x, reach, (x, top)); self.pin(names[1], x, -reach, (x, bottom)); self.named(x + 0.05, top + 0.05, x + 0.05, bottom - 0.05 - NAME)
    def named(self, xi, yi, xc, yc): self.instance, self.cell = (xi, yi), (xc, yc)
    def output(self, name, x, y, out, inverted=False):
        """from the tip of a body at x to the pin at out, with a bubble when inverted"""
        if inverted: self.circle(x + DOT / 2, y, DOT); x += DOT
        self.pin(name, out, y, (x, y)); self.text(out - 0.01, y + 0.045, name, 'centerRight')
def on_grid(x): return math.ceil(x / GRID - 1e-9) * GRID
def curve(f, a, b, n=16): return [f(a + (b - a) * i / n) for i in range(n + 1)]
# ---- gates
def body_and(s, x, h, y=0.0, flat=0.1875):
    """returns the tip, and where the upper edge is at a given x"""
    s.line((x + flat, y + h), (x, y + h), (x, y - h), (x + flat, y - h)); s.arcs.append((x + flat, y, h, -90, 180))
    return x + flat + h, lambda p: h if p <= x + flat else math.sqrt(h * h - (p - x - flat) ** 2)
def back(h, y):
    """how far the curved back of an OR reaches into the body at height y from its axis"""
    depth = 0.09 if h < 0.4 else 0.12; return depth * (1 - (y / h) ** 2)
def body_or(s, x, h, width, y=0.0, exclusive=False):
    flat = 0.125; reach = width - flat; r = (reach ** 2 + h ** 2) / (2 * h)                 # the two edges are circles that leave the flat part without a corner
    edge = lambda p: h if p <= x + flat else h - r + math.sqrt(r * r - (p - x - flat) ** 2)
    for sign in (1, -1): s.line((x, y + sign * h), *[(p, y + sign * edge(p)) for p in curve(lambda t: t, x + flat, x + width)])
    for shift in (0, 0.0625) if exclusive else (0,): s.line(*curve(lambda t: (x + back(h, t) - shift, y + t), -h, h))
    return x + width, edge
OR_WIDTH = {0.25: 0.5, 0.375: 0.625, 0.5: 0.8125, 0.3125: 0.5625, 0.4375: 0.75, 0.5625: 0.875}        # half height -> length, so that every output lies on the grid
def gate(inputs, output, kind, inverted, **_):
    """AND, OR or XOR with two to four inputs, or their inverted forms; an input named ..._N gets a bubble"""
    s = Symbol(); h = 0.125 * len(inputs) if len(inputs) > 1 else 0.25
    tip, edge = body_and(s, X0, h) if kind == 'and' else body_or(s, X0, h, OR_WIDTH[h], exclusive=kind == 'xor')
    for i, name in enumerate(inputs):
        y = PITCH * ((len(inputs) - 1) / 2 - i); x = X0 if kind == 'and' else X0 + back(h, y) - (0.0625 if kind == 'xor' else 0)
        if name.endswith('_N'): s.circle(x - DOT / 2, y, DOT); x -= DOT
        s.pin(name, 0.0, y, (x, y)); s.text(X0 + (0.025 if kind == 'and' else back(h, y) + 0.025), y, name)
    s.output(output, tip, 0.0, on_grid(tip + DOT * inverted + LEAD), inverted); s.supplies(0.3125, edge(0.3125), -edge(0.3125), h + 0.1875); return s
def two_stage(legs, output, second, inverted, **_):
    """AND-OR, OR-AND and their inverted forms: legs = lists of inputs; a leg of one input goes straight to the second gate"""
    s = Symbol(); n = sum(map(len, legs)); h = 0.125 * n - 0.0625; x2 = 0.6875; y = PITCH * (n - 1) / 2
    enter = lambda y: x2 + (back(h, y) if second == 'or' else 0)
    for leg in legs:
        ys = [y - PITCH * i for i in range(len(leg))]; y -= PITCH * len(leg); middle = sum(ys) / len(ys)
        if len(leg) == 1: s.pin(leg[0], 0.0, middle, (enter(middle), middle)); s.text(X0 + 0.025, middle + 0.045, leg[0]); continue
        if second == 'or': tip = body_and(s, X0, 0.1875, middle, 0.125)[0]
        else: tip = body_or(s, X0, 0.1875, 0.375, middle)[0]
        for name, p in zip(leg, ys): x = X0 + (0 if second == 'or' else back(0.1875, p - middle)); s.pin(name, 0.0, p, (x, p)); s.text(x + 0.02, p, name)
        s.line((tip, middle), (enter(middle), middle))
    tip, edge = body_or(s, x2, h, OR_WIDTH[h]) if second == 'or' else body_and(s, x2, h)
    s.output(output, tip, 0.0, on_grid(tip + DOT * inverted + LEAD), inverted); s.supplies(0.8125, edge(0.8125), -edge(0.8125), h + 0.1875); return s
def triangle(s, x, y, h, w): s.line((x, y + h), (x + w, y), (x, y - h), (x, y + h)); return x + w
def buffer(inputs, output, inverted, enable=None, **_):
    s = Symbol(); h, w = 0.21875, 0.375; tip = triangle(s, X0, 0.0, h, w); edge = lambda x: h * (1 - (x - X0) / w)
    s.pin(inputs[0], 0.0, 0.0, (X0, 0.0)); s.text(X0 + 0.025, 0.0, inputs[0]); s.output(output, tip, 0.0, on_grid(tip + DOT * inverted + LEAD), inverted); s.supplies(0.25, edge(0.25), -edge(0.25), 0.4375)
    if enable:
        x = 0.4375; top = -edge(x); s.circle(x, top - DOT / 2, DOT); s.pin(enable, x, -0.4375, (x, top - DOT)); s.text(x + 0.04, -0.27, enable); s.named(0.3, 0.26, x + 0.05, -0.4375)
    return s
def delay(inputs, output, label, **_):
    """two strokes with the delay between them"""
    s = Symbol(); s.box(X0, -0.1875, X0 + 0.5, 0.1875); s.pin(inputs[0], 0.0, 0.0, (X0, 0.0)); s.text(X0 + 0.02, 0.0, inputs[0]); a, b = X0 + 0.13, X0 + 0.44
    s.line((a, 0.03), (b, 0.03))
    for x in (a, b): s.line((x, 0.075), (x, -0.015))
    s.text((a + b) / 2, -0.09, label, 'centerCenter'); s.output(output, X0 + 0.5, 0.0, 0.8125); s.supplies(0.3125, 0.1875, -0.1875, 0.4375); return s
# ---- registers, multiplexers and the rest
def register(inputs, outputs, clock=None, clear=None, preset=None, title='', high=None, width=0.875, **_):
    """a box: inputs left, clock with its triangle at the bottom left, outputs right, clear below and preset above; names in _N and _B are active low"""
    s = Symbol(); left = inputs + ([clock] if clock else []); n = len(left); high = high or max(0.4375, 0.125 * n + 0.125); span = high - 0.1875 if n < 3 or high > 0.5 else 0.25; x2 = X0 + width
    if n == 3: ys = [0.25, 0.0, -0.25]
    elif n == 2: ys = [0.25, -0.25]
    else: ys = [PITCH * ((n - 1) / 2 - i) for i in range(n)]
    s.box(X0, -high, x2, high)
    for name, y in zip(left, ys):
        x = X0
        if name.endswith('_N'): s.circle(x - DOT / 2, y, DOT); x -= DOT
        s.pin(name, 0.0, y, (x, y)); arrow = 0.09 if name == clock and title != 'latch' else 0
        if arrow: s.line((X0, y + 0.06), (X0 + arrow, y), (X0, y - 0.06))
        s.text(X0 + arrow + 0.03, y, name)
    for name, y in zip(outputs, (ys[0], ys[-1])):
        x = x2
        if name.endswith('_N'): s.circle(x + DOT / 2, y, DOT); x += DOT
        s.pin(name, on_grid(x2 + LEAD), y, (x, y)); s.text(x2 - 0.03, y, name, 'centerRight')
    s.supplies(0.3125, high, -high, high + 0.1875)
    for name, sign in ((preset, 1), (clear, -1)):
        if name: s.circle(0.625, sign * (high + DOT / 2), DOT); s.pin(name, 0.625, sign * (high + 0.1875), (0.625, sign * (high + DOT))); s.text(0.625, sign * (high - 0.05), name, 'centerCenter')
    if preset: s.instance = (0.69, high + 0.05)
    if clear: s.cell = (0.69, -high - 0.05 - NAME)
    if title: s.text(X0 + width / 2, 0.0, title, 'centerCenter')
    return s
def mux(data, select, output, **_):
    s = Symbol(); n = len(data); h = 0.125 * n + 0.1875; w, slope = (0.375, 0.125) if n == 2 else (0.625, 0.1875); x2 = X0 + w; edge = lambda x: h - slope * (x - X0) / w; reach = on_grid(h + LEAD)
    s.line((X0, h), (x2, h - slope), (x2, slope - h), (X0, -h), (X0, h))
    for i, name in enumerate(data): y = PITCH * ((n - 1) / 2 - i); s.pin(name, 0.0, y, (X0, y)); s.text(X0 + 0.03, y, name)
    for i, name in enumerate(select): x = 0.4375 + PITCH * i; s.pin(name, x, -reach, (x, -edge(x))); s.text(x, 0.06 - edge(x), name, 'centerCenter')
    s.output(output, x2, 0.0, x2 + LEAD); s.supplies(0.25, edge(0.25), -edge(0.25), reach); s.cell = (0.4375 + PITCH * (len(select) - 1) + 0.05, -reach); return s
def constant(output, value, **_):
    s = Symbol(); s.box(X0, -0.125, X0 + 0.25, 0.125); s.text(X0 + 0.125, 0.0, value, 'centerCenter', 0.125); s.pin(output, 0.625, 0.0, (X0 + 0.25, 0.0)); s.text(0.64, 0.05, output, 'centerLeft'); s.supplies(0.3125, 0.125, -0.125, 0.4375); return s
def capacitor(**_):
    s = Symbol(); [s.line((0.0, y), (0.25, y)) for y in (0.03, -0.03)]; s.supplies(0.125, 0.03, -0.03, 0.1875); return s
def filler(**_):
    s = Symbol(); s.box(0.0, -0.0625, 0.25, 0.0625); s.line((0.0, -0.0625), (0.25, 0.0625)); s.line((0.0, 0.0625), (0.25, -0.0625)); s.supplies(0.125, 0.0625, -0.0625, 0.1875); return s
def antenna(inputs, **_):
    """the two diodes from the net to the supplies"""
    s = Symbol(); x = 0.25; s.pin(inputs[0], 0.0, 0.0, (x, 0.0)); s.text(0.03, 0.045, inputs[0])
    for y in (0.1, -0.2): s.solid.append([(x - 0.06, y), (x + 0.06, y), (x, y + 0.1)]); s.line((x - 0.06, y + 0.1), (x + 0.06, y + 0.1))
    s.line((x, 0.1), (x, -0.1)); s.supplies(x, 0.2, -0.2, 0.4375); return s
def keeper(pins, **_):
    """a bus keeper: two inverters in a ring"""
    s = Symbol(); s.pin(pins[0], 0.0, 0.0, (0.1875, 0.0)); s.text(0.03, 0.045, pins[0]); a, b = 0.1875, 0.6875
    for y, d in ((0.11, 1), (-0.11, -1)):
        x1, x2 = (0.3125, 0.5) if d > 0 else (0.5625, 0.375); s.line((x1, y + 0.09), (x2, y), (x1, y - 0.09), (x1, y + 0.09)); s.circle(x2 + d * DOT / 2, y, DOT); s.line((x1, y), (a if d > 0 else b, y)); s.line((x2 + d * DOT, y), (b if d > 0 else a, y))
    s.line((a, 0.11), (a, -0.11)); s.line((b, 0.11), (b, -0.11)); s.supplies(0.4375, 0.14, -0.14, 0.4375); s.named(0.4875, 0.25, 0.4875, -0.3125); return s
# ---- pads and memories
def pad(core, pads, supplies, label, way, **_):
    """an input/output cell: the core stands left, the bond pad right (square with a cross); way: in, out, both, tri, plain or the supply it feeds"""
    s = Symbol(); x2, h = 1.6875, 0.5; s.box(X0, -h, x2, h); y_pad = 0.0
    for i, name in enumerate([n for n in supplies if SUPPLY_TOP.match(n)]): s.pin(name, 0.5 + 0.625 * i, h + 0.1875, (0.5 + 0.625 * i, h)); s.text(0.5 + 0.625 * i, h - 0.05, name, 'centerCenter')
    for i, name in enumerate([n for n in supplies if not SUPPLY_TOP.match(n)]): s.pin(name, 0.5 + 0.625 * i, -h - 0.1875, (0.5 + 0.625 * i, -h)); s.text(0.5 + 0.625 * i, 0.05 - h, name, 'centerCenter')
    s.named(1.175, h + 0.05, 1.175, -h - 0.05 - NAME); bond = 2.0
    if way in ('in', 'out', 'both', 'tri', 'plain'):
        q = 0.14; c = x2 - 0.25; s.box(c - q, -q, c + q, q); s.line((c - q, -q), (c + q, q)); s.line((c - q, q), (c + q, -q)); node = c - q
        for name in pads: s.pin(name, bond, y_pad, (c + q, 0.0)); s.text(x2 + 0.03, 0.045, name)
        drive, receive = way in ('out', 'both', 'tri'), way in ('in', 'both'); yd = 0.1875 if way == 'both' else 0.0; yr = -0.25 if way == 'both' else 0.0
        if drive:
            data = core[0]; s.pin(data, 0.0, yd, (0.75, yd)); s.text(X0 + 0.03, yd + 0.045, data); tip = triangle(s, 0.75, yd, 0.125, 0.25); s.line((tip, yd), (1.125, yd), (1.125, 0.0), (node, 0.0)) if yd else s.line((tip, yd), (node, yd)); s.text(0.87, yd + 0.13, label)
            if len(core) > 1 and way != 'out': e = core[1]; ye = yd - 0.1875 if way == 'both' else -0.25; s.pin(e, 0.0, ye, (0.84, ye), (0.84, yd - 0.08)); s.text(X0 + 0.03, ye + 0.045, e)
        if receive:
            data = core[-1]; s.pin(data, 0.0, yr, (0.75, yr)); s.text(X0 + 0.03, yr + 0.045, data); s.line((1.0, yr + 0.11), (0.75, yr), (1.0, yr - 0.11), (1.0, yr + 0.11)); s.line((1.0, yr), (1.125, yr), (1.125, 0.0)) if yr else s.line((1.0, yr), (node, yr))
        if way == 'plain': # the pad itself, and the same net behind a resistor for a gate
            for i, name in enumerate(core):
                s.pin(name, 0.0, 0.0, (0.5, 0.0), *[(0.53 + 0.06 * k, 0.05 * (-1) ** k) for k in range(5)], (0.8, 0.0), (node, 0.0)); s.text(X0 + 0.03, 0.045, name)
    else: s.text((X0 + x2) / 2, 0.0, label, 'centerCenter', 0.1)
    return s
def split(name): m = re.fullmatch(r'(.+?)(<[\d:]+>)?', name); return m[1], m[2] or ''
def block(pins, title, notes=(), outputs=(), width=None, **_):
    """a box: pins = list of groups of names; each group stands together, left the inputs, right the outputs beside the last input of the group"""
    s = Symbol(); flat = [n for g in pins for n in g]; top = [n for n in flat if SUPPLY_TOP.match(n)]; bottom = [n for n in flat if SUPPLY_BOTTOM.match(n)]; left, right, y = [], [], 0.0
    for g in pins:
        ins = [n for n in g if n not in outputs and n not in top and n not in bottom]; outs = [n for n in g if n in outputs]
        if not ins + outs: continue
        for i, n in enumerate(ins): left.append((n, y - PITCH * i))
        for i, n in enumerate(outs): right.append((n, y - PITCH * i))
        y -= PITCH * (max(len(ins), len(outs)) + 1)
    low = y + PITCH; reach = max([0.07 * len(n) * PIN / 0.05 for n in flat] + [0.3]); width = width or max(on_grid(2 * reach * 0.75 + 0.5), 0.25 * (max(len(top), len(bottom)) + 1), 1.0); width = math.ceil(width / 0.125) * 0.125
    y1, y2 = low - 0.25, 0.375 + 0.125 * (len(notes) + bool(title)); x2 = X0 + width; s.box(X0, y1, x2, y2); shift = 0.0
    for n, y in left:
        s.pin(n, 0.0, y, (X0, y)); clock = re.search(r'CLK$', n)
        if clock: s.line((X0, y + 0.06), (X0 + 0.09, y), (X0, y - 0.06))
        s.text(X0 + (0.12 if clock else 0.03), y, n)
    for n, y in right: s.pin(n, x2 + X0, y, (x2, y)); s.text(x2 - 0.03, y, n, 'centerRight')
    for names, edge, sign in ((top, y2, 1), (bottom, y1, -1)):
        for i, n in enumerate(names): x = X0 + PITCH * (i + 1) * (2 if len(names) * 0.5 < width else 1); s.pin(n, x, edge + sign * 0.1875, (x, edge)); s.text(x, edge - sign * 0.05, n, 'centerCenter')
    if title: s.text(X0 + width / 2, y2 - 0.19, title, 'centerCenter', NAME)
    for i, n in enumerate(notes): s.text(X0 + width / 2, y2 - 0.19 - 0.125 * (i + 1), n, 'centerCenter')
    s.named(x2 + 0.03, y2 + 0.03, x2 + 0.03, y1 - 0.03 - NAME); return s
