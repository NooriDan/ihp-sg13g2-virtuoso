"""Fill for a layout with IHP's own macros, and the density of every layer before and after:
klayout -b <layout.gds> -r fill.py -rd cell=<top cell> -rd out=<name>_fill.gds -rd table=<text file> [-rd shapes=<text file>] [-rd groups=ActGatP,Metal,TopMetal] [-rd box=x1,y1,x2,y2]
The result holds fill rectangles only, in one cell with the name of the file `out`; `shapes` is the same as text, one line for each: layer, x1, y1, x2, y2 in um. Settings: fill.json beside this file (config/fill.toml of the source)."""
import json, os
import pya
HERE = os.path.dirname(os.path.abspath(__file__)); C = json.load(open(HERE + '/fill.json')); KIT = os.path.dirname(HERE)
LIMIT = json.load(open(f'{KIT}/{C["limits"]}'))['drc_rules']
given = globals()
def pair(s): return tuple(map(int, s.split('/')))
def region(layout, cell, layers): return sum((pya.Region(cell.begin_shapes_rec(layout.layer(*pair(l)))) for l in layers), pya.Region()).merged()
def material(layout, cell, l):
    r = region(layout, cell, [*l['drawn'], l['fill']]); return r - region(layout, cell, [l['slit']]) if 'slit' in l else r
def steps(low, high, size):
    """where the windows of the local rules begin along one side: every half window, and one that ends at the edge"""
    if high - low <= size: return [low]
    return sorted({*range(low, high - size + 1, size // 2), high - size})
def density(layout, cell, box):
    """{layer: (whole block, smallest window, largest window)}"""
    size = round(C['window'] / layout.dbu); out = {}
    for l in C['layer']:
        m = material(layout, cell, l) & pya.Region(box); w = [pya.Box(x, y, x + size, y + size) & box for x in steps(box.left, box.right, size) for y in steps(box.bottom, box.top, size)] if 'local' in l else []
        part = [(m & pya.Region(b)).area() / b.area() for b in w]; out[l['name']] = (m.area() / box.area(), min(part, default=None), max(part, default=None))
    return out
def words(before, after, box, dbu):
    percent = lambda v: '     -' if v is None else f'{v * 100:5.1f}%'; limit = lambda names: [LIMIT[n] if n else None for n in names]; lines = []; missed = []
    w, h = box.width() * dbu, box.height() * dbu; small = w <= C['window'] and h <= C['window']
    lines.append(f'{cell}: {w:.2f} x {h:.2f} um\n\n{"layer":10} {"before":>7} {"after":>7}   {"allowed":>15}   {"lowest and highest window":>27}')
    for l in C['layer']:
        n = l['name']; low, high = limit(l['global']); a = after[n][0]; state = 'below the minimum' if low is not None and a < low else 'above the maximum' if high is not None and a > high else ''
        if 'local' in l and not small:
            lo, hi = limit(l['local']); state = state or ('a window is below the minimum' if after[n][1] < lo else 'a window is above the maximum' if after[n][2] > hi else '')
        if state: missed.append(n)
        lines.append(f'{n:10} {percent(before[n][0]):>7} {percent(a):>7}   {percent(low).strip():>6} to {percent(high).strip():>5}   {"" if small or "local" not in l else percent(after[n][1]) + " to " + percent(after[n][2]):>27}   {state}'.rstrip())
    lines.append(f'\nThe limits hold for a finished chip, and for Activ and Metal1 to Metal5 also for each window of {C["window"]} x {C["window"]} um.')
    if small: lines.append('This block is smaller than one window: its surroundings on the chip count too, so a value outside the limits here is not an error yet.')
    lines.append('Fill adds capacitance to the wires beside it: extract and simulate again with the fill in place.'); return '\n'.join(lines) + '\n', missed
def main():
    view = pya.CellView.active(); layout = view.layout(); top = layout.cell(cell); dbu = layout.dbu; assert top is not None, f'no cell {cell} in the layout'
    view.cell = top; seal = layout.layer(*pair(C['seal']))
    # the area that density refers to: the edge of the chip, else of the block, else what is drawn
    edge = region(layout, top, [C['edge']]); box = edge.bbox() if not edge.is_empty() else pya.DBox(*map(float, given['box'].split(','))).to_itype(dbu) if given.get('box') else region(layout, top, [d for l in C['layer'] for d in l['drawn']]).bbox()
    assert not box.empty(), 'the layout has no shape on a layer that is counted'
    before = density(layout, top, box); groups = [g for g in given.get('groups', ','.join(C['group'])).split(',') if g]; old = {l['fill']: region(layout, top, [l['fill']]) for l in C['layer']}
    ring = pya.Region(top.begin_shapes_rec(seal)).merged()
    if ring.holes().is_empty():                     # without a seal ring: one for the macros, around what may be filled
        d = round(C['margin'] / dbu); inside = box.enlarged(-d, -d); assert inside.width() > 0 and inside.height() > 0, 'the block is too small for fill'
        top.shapes(seal).insert(pya.Region(box.enlarged(d, d)) - pya.Region(inside))
    for g in groups:
        m = pya.Macro(f'{KIT}/{C["macros"] % g}')
        for k, v in C['distance'].items():
            if f"'{k}' => " in m.text: head, tail = m.text.split(f"'{k}' => ", 1); m.text = f"{head}'{k}' => {v}" + tail[len(tail) - len(tail.lstrip('0123456789.')):]
        m.run()
    new = pya.Layout(); new.dbu = dbu; lines = []; cv = new.create_cell(os.path.splitext(os.path.basename(out))[0]); count = {}
    for l in C['layer']:
        r = region(layout, top, [l['fill']]) - old[l['fill']]; count[l['name']] = r.count(); assert r.is_box() or all(p.is_box() for p in r.each()); b = [p.bbox().to_dtype(dbu) for p in r.each()]; lines += [f'{l["name"]} {x.left:.4f} {x.bottom:.4f} {x.right:.4f} {x.top:.4f}' for x in b]; cv.shapes(new.layer(*pair(l['fill']))).insert(r)
    text, missed = words(before, density(layout, top, box), box, dbu)
    new.write(out)
    if given.get('shapes'): open(given['shapes'], 'w').write('\n'.join(lines) + '\n')
    open(table, 'w').write(text + 'Fill shapes: ' + ', '.join(f'{k} {v}' for k, v in count.items()) + '\n'); print(text)
main()
