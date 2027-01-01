"""make cells-xor: every layout of a library against IHP's GDS file, layer by layer, shapes and labels: klayout -b -r cells/xor.py -rd library=<name> -rd gds=<from Virtuoso>"""
import glob, os, re, sys
import pya
sys.path[:0] = [os.environ['PORT'] + '/cells', os.environ['PORT'] + '/gen']
from conf import load, site
def strings(layout, li): return {s.text_string for c in layout.each_cell() for s in c.shapes(li).each(pya.Shapes.STexts)} if li is not None else set()
def labels(one, other, names):
    """how many labels have no equal one (same text, same place) on the other side; text by text, as small squares, so that the hierarchy can stay"""
    return sum((a.with_text(s, False).polygons(1) ^ b.with_text(s, False).polygons(1)).count() for a, b in [(one, other)] for s in names)
def main():
    c = load('cells')['library'][library]; ours = pya.Layout(); ours.read(gds); rule = re.compile(c['cells']); same, bad, used, seen = 0, [], set(), 0; ignored = {}
    for f in sorted(glob.glob(f'{site("IHP")}/{c["gds"]}')):
        ref = pya.Layout(); ref.read(f); deep = pya.DeepShapeStore(); assert ref.dbu == ours.dbu
        names = [x.name for x in ref.each_cell() if rule.search(x.name) or ('symbols' in c and ours.cell(x.name))]
        for n in names:
            a, b = ref.cell(n), ours.cell(n)
            if b is None:
                if os.environ.get('TRIAL') != '1': bad.append(f'{n}: not in the library')
                continue
            d = []; seen += 1; layers = {(i.layer, i.datatype): None for l in (ref, ours) for i in l.layer_infos()}
            for l, t in sorted(layers):
                i, j = ref.find_layer(l, t), ours.find_layer(l, t); p = pya.Region(a.begin_shapes_rec(i), deep) if i is not None else pya.Region(); q = pya.Region(b.begin_shapes_rec(j), deep) if j is not None else pya.Region()
                if not p.is_empty(): used.add((l, t))
                if f'{l}/{t}' in c.get('ignored_layers', []): ignored[f'{l}/{t}'] = ignored.get(f'{l}/{t}', 0) + p.count(); continue
                x = p ^ q
                if not x.is_empty(): d.append(f'{l}/{t}: {x.count()} areas, {x.area() * ref.dbu ** 2:.4f} um2 at {x.bbox()}')
                u, v = (pya.Texts(x.begin_shapes_rec(k), deep) if k is not None else pya.Texts() for x, k in ((a, i), (b, j))); wrong = labels(u, v, strings(ref, i) | strings(ours, j)) or abs(u.count() - v.count())
                if u.count(): used.add((l, t))
                if wrong: d.append(f'{l}/{t}: {wrong} labels differ')
            if d: bad.append(f'{n}: ' + '; '.join(d))
            else: same += 1
    print(f'{library}: {same} of {seen} layouts equal to IHP\'s on all of {len(used)} layers, shapes and labels')
    for k, n in ignored.items(): print(f'  layer {k}, {n} shapes: not in the library, see config/cells.toml')
    for b in bad[:20]: print('  ', b[:300])
    print(f'{"FAIL" if bad or not same else "PASS"}  {library} layouts')
    if bad or not same: sys.exit(1)         # a number: KLayout ends with 0 after sys.exit(True) and SystemExit('text')
main()
