"""for test/fill.py: puts the fill over the layout, and says what the fill holds: klayout -b -r fill_merge.py -rd layout= -rd fill= -rd cell= -rd out= -rd report="""
import json, os, sys
import pya
sys.path.insert(0, os.environ['PORT'] + '/gen')
from conf import load
C = load('fill'); a = pya.Layout(); a.read(layout); b = pya.Layout(); b.read(fill); top = a.cell(cell); f = b.top_cell(); n = a.create_cell(f.name); pair = lambda s: tuple(map(int, s.split('/')))
def on(c, l, s): i = l.find_layer(*pair(s)); return pya.Region(c.begin_shapes_rec(i)).merged() if i is not None else pya.Region()
bad = {}; allowed = {pair(l['fill']) for l in C['layer']}; rect = other = 0
for i in b.layer_infos():
    for s in f.shapes(b.find_layer(i)).each(): ok = (s.is_box() or s.is_polygon() and s.polygon.is_box()) and (i.layer, i.datatype) in allowed; rect += ok; other += not ok
    n.shapes(a.layer(i)).insert(f.shapes(b.find_layer(i)))
for l in C['layer']:                          # 23 = nofill of the same layer, 160/0 = no metal fill at all
    x = on(f, b, l['fill']) & (on(top, a, l['fill'].split('/')[0] + '/23') + (on(top, a, '160/0') if l['group'] != 'ActGatP' else pya.Region()))
    if not x.is_empty(): bad[l['name']] = x.area() * a.dbu ** 2
top.insert(pya.CellInstArray(n.cell_index(), pya.Trans())); a.write(out); json.dump(dict(rectangles=rect, other=other + sum(1 for _ in f.each_inst()), forbidden=bad), open(report, 'w'))
