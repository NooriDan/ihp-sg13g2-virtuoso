"""Which shape each cell of a library gets, from config/cells.toml and IHP's pins: symbol(...) returns a drawing of cells/draw.py."""
import re
import draw
def family(cell): return re.sub(r'_\d+$', '', cell.removeprefix('sg13g2_'))
def tall(name): return 'x'.join(name) if isinstance(name, tuple) else name
def standard(cell, pins, conf):
    """pins: {name: direction}"""
    f = family(cell); c = dict(conf['symbol'][f]); shape = c.pop('shape'); ins = [p for p, d in pins.items() if d == 'input']; outs = [p for p, d in pins.items() if d == 'output']
    if shape in ('gate', 'two_stage', 'buffer', 'delay', 'mux', 'constant'): c['output'] = outs[0]
    if shape in ('gate', 'buffer', 'delay', 'antenna'): c.setdefault('inputs', ins or [p for p in pins if p not in ('VDD', 'VSS')])
    if shape == 'register': c['outputs'] = sorted(outs, key=lambda n: n.endswith('_N'))
    if shape == 'keeper': c['pins'] = [p for p in pins if p not in ('VDD', 'VSS')]
    return getattr(draw, shape)(**c)
def pad(cell, pins, conf):
    c = conf['pad'][cell]; supplies = [p for p in pins if re.fullmatch(r'(io)?v(dd|ss)', p)]
    return draw.pad([p for p in c.get('core', [])], [p for p in pins if p == 'pad'], supplies, c.get('label', ''), c['way'])
def memory(cell, buses, conf):
    """buses: pin names in bus notation"""
    m = re.search(r'([12])P_(\d+)x(\d+)_c(\d)(_bm_bist)?', cell); named = {draw.split(b)[0]: b for b in buses}; groups, used = [], set()
    for port in 'AB'[:int(m[1])]:
        for g in conf['memory']['groups']: groups.append([named[p % port] for p in g if p % port in named]); used.update(groups[-1])
    groups.append([b for b in buses if b not in used]); outputs = [named[p % q] for q in 'AB' for p in conf['memory']['outputs'] if p % q in named]
    notes = [f'{m[2]} words of {m[3]} bits', 'one port' if m[1] == '1' else 'two ports'] + (['bit mask, self-test'] if m[5] else [])
    return draw.block(groups, 'static memory', notes, outputs)
def inner(cell, buses, directions):
    """a box for a block inside a memory"""
    outs = [b for b in buses if directions.get(draw.split(b)[0]) == 'output']; return draw.block([buses], '', (), outs or [b for i, b in enumerate(x for x in buses if not (draw.SUPPLY_TOP.match(x) or draw.SUPPLY_BOTTOM.match(x))) if i % 2])
