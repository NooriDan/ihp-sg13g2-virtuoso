"""all cells of a library side by side in one layout, 20 um apart: klayout -b -r cells/chip.py -rd input=a.gds -rd cells=<file with names> -rd output=chip.gds; writes chip.json with the box of each cell"""
import json
import pya
l = pya.Layout(); l.read(input); names = [n.strip() for n in open(cells) if n.strip()]; top = l.create_cell('chip'); x = y = high = 0; gap = 20000; at = {}
for n in names:
    b = l.cell(n).bbox()
    if x > 600000: x, y, high = 0, y + high + gap, 0
    top.insert(pya.CellInstArray(l.cell(n).cell_index(), pya.Trans(x - b.left, y - b.bottom))); at[n] = [x / 1000, y / 1000, (x + b.width()) / 1000, (y + b.height()) / 1000]; x += b.width() + gap; high = max(high, b.height())
o = pya.SaveLayoutOptions(); o.select_cell(top.cell_index()); l.write(output, o); json.dump(at, open(output.replace('.gds', '.json'), 'w'))
