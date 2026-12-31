# Per-layer XOR and text comparison: a = KLayout reference, b = Virtuoso stream.
import pya, json
A, B = pya.Layout(), pya.Layout(); A.read(a); B.read(b)
res, good, near = {}, 0, 0
def regs(ly, name):
    c = ly.cell(name); r, t = {}, {}
    if c is None: return None, None
    for li in ly.layer_indexes():
        i = ly.get_info(li); k = f'{i.layer}/{i.datatype}'
        g = pya.Region(c.begin_shapes_rec(li)); g.merge()
        if not g.is_empty(): r[k] = g
        it = c.begin_shapes_rec(li); it.shape_flags = pya.Shapes.STexts
        x = sorted((s.shape().text_string, (s.trans() * s.shape().text_pos).x, (s.trans() * s.shape().text_pos).y) for s in it.each())
        if x: t[k] = x
    return r, t
for c in json.load(open(cases)):
    ra, ta = regs(A, c['name']); rb, tb = regs(B, c['name']); d = {}
    if ra is None or rb is None: res[c['name']] = 'missing in ' + ('reference' if ra is None else 'virtuoso'); continue
    for k in sorted(set(ra) | set(rb)):
        x = ra.get(k, pya.Region()) ^ rb.get(k, pya.Region())
        if not x.is_empty(): d[k] = dict(area=x.area() / 1e6, n=x.count(), box=str(x.bbox()), sliver=x.sized(-1).is_empty())
    if ta != tb: d['text'] = [sorted(set(sum(ta.values(), [])) - set(sum(tb.values(), [])))[:4], sorted(set(sum(tb.values(), [])) - set(sum(ta.values(), [])))[:4]]
    res[c['name']] = d or 'same'; good += not d; near += bool(d) and all(k != 'text' and v['sliver'] for k, v in d.items())
json.dump(res, open(out, 'w'), indent=1)
print('identical', good, 'of', len(res), '| only differences below 2 nm:', near)
for k, v in list(res.items()):
    if v != 'same': print(k, str(v)[:int(globals().get('width', 160))])
print('PASS  layouts' if res and good + near == len(res) else 'FAIL  layouts')      # the caller looks for this line: KLayout has no exit status of its own
