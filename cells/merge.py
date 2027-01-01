"""One GDS file for a library from IHP's files: klayout -b -r cells/merge.py -rd library=<name> -rd out=<folder>
A library of one file goes through unchanged. IHP writes one file for each memory with equal names for different blocks, so blocks are compared, in the
layout and in the netlist at once: what is equal in both is kept once, what differs gets the size of its memory in the name. Writes <out>/cells.gds and
<out>/names.json: {source: {IHP's name without the size: our name}}. The check `make cells-xor` compares the result with IHP's files."""
import glob, hashlib, json, os, re, sys
import pya
sys.path[:0] = [os.environ['PORT'] + '/cells', os.environ['PORT'] + '/gen']
import read
from read import common
from conf import load, site
def stop(text): print('FAIL  ' + text); sys.exit(1)      # a number: KLayout ends with 0 after SystemExit('text')
def content(layout, cell, rule):
    """(hash of the shapes and of the names and places of the sub-cells, the sub-cells)"""
    parts = []
    for li in layout.layer_indexes():
        shapes = sorted(str(s) for s in cell.shapes(li).each())
        if shapes: i = layout.get_info(li); parts.append(f'{i.layer}/{i.datatype}:' + ';'.join(shapes))
    below = sorted(f'{common(i.cell.name, rule)} {i.cell_inst}'.replace(f'#{i.cell_index}', '') for i in cell.each_inst())
    return hashlib.md5('\n'.join(sorted(parts) + below).encode()).hexdigest(), {i.cell.name for i in cell.each_inst()}
def circuit(cell, rule):
    text = ' '.join(cell.pins) + '\n' + '\n'.join(f'{d.name} {common(d.model, rule) if d.cell else d.model} {" ".join(d.nets)} {sorted(d.params.items())}' for d in cell.devices)
    return hashlib.md5(text.encode()).hexdigest(), {d.model for d in cell.devices if d.cell}
def read_source(file, c):
    layout = pya.Layout(); layout.read(file)
    for text in c.get('ignored_layers', []):
        for li in layout.layer_indexes():
            i = layout.get_info(li)
            if f'{i.layer}/{i.datatype}' == text: layout.delete_layer(li)
    if c.get('dissolve'):
        rule = re.compile(c['dissolve']); gone = [x for x in layout.each_cell() if rule.match(x.name)]; index = {x.cell_index() for x in gone}
        for x in gone: x.flatten(-1, False)
        for cell in layout.each_cell():
            if cell.cell_index() in index: continue
            hit = [i.cell_inst for i in cell.each_inst() if i.cell_index in index]
            if not hit: continue
            rest = [i.cell_inst for i in cell.each_inst() if i.cell_index not in index]; cell.clear_insts(); [cell.insert(i) for i in rest]
            for i in hit:
                for li in layout.layer_indexes():
                    shapes = layout.cell(i.cell_index).shapes(li)
                    if shapes.size():
                        for place in i.each_cplx_trans(): cell.shapes(li).insert(shapes, place)
        layout.delete_cells(sorted(index))
    return layout
def choose(sources, rule, tag):
    """sources: {source: {name: (content, children)}}. Blocks are equal when their content is and their sub-blocks are; returns {source: {name: new name}}"""
    key = {(s, n): c for s, cells in sources.items() for n, (c, _) in cells.items()}; count = 0; short = lambda n: common(n, rule)
    while True:
        new = {(s, n): hashlib.md5(repr((key[s, n], sorted((x, key[s, x]) for x in map(short, cells[n][1]) if (s, x) in key))).encode()).hexdigest() for s, cells in sources.items() for n in cells}
        if len(set(new.values())) == count: break
        key, count = new, len(set(new.values()))
    kinds = {}
    for (s, n), k in key.items(): kinds.setdefault(n, {}).setdefault(k, s)
    return {s: {n: n + ('_' + re.search(tag, kinds[n][key[s, n]])[0] if len(kinds[n]) > 1 else '') for n in cells} for s, cells in sources.items()}
def main():
    c = load('cells')['library'][library]; files = lambda k: sorted(glob.glob(f'{site("IHP")}/{c[k]}')); rule = c.get('common_name'); layouts, sources = {}, {}
    netlists = {os.path.splitext(os.path.basename(f))[0]: read.cdl(open(f).read()) for f in files('cdl')}
    for file in files('gds'):
        s = os.path.splitext(os.path.basename(file))[0]
        if rule and os.environ.get('TRIAL') == '1' and s not in c['trial']: continue
        layouts[s] = l = read_source(file, c); cells = {}
        for cell in l.each_cell():
            if (k := common(cell.name, rule)) in cells: stop(f'{s}: two layout cells would get the name {k}')
            cells[k] = content(l, cell, rule)
        for name, cell in read.below(netlists.get(s, {}), s if rule else None).items():      # the netlist and the layout of a block may have different names in IHP's files
            h, below = circuit(cell, rule); old = cells.get(common(name, rule), ('', set())); cells[common(name, rule)] = (old[0] + h, old[1] | below)
        sources[s] = cells
    names = choose(sources, rule, c['size_tag']) if rule else {s: {n: n for n in cells} for s, cells in sources.items()}
    def new_name(s, n): return names[s][common(n, rule)]
    made = pya.Layout(); made.dbu = 0.001; done = {}
    for s, l in layouts.items():
        if l.dbu != made.dbu: stop(f'{s}: a grid of {l.dbu} um')
        layer = {li: made.layer(l.get_info(li)) for li in l.layer_indexes()}
        for ci in l.each_cell_bottom_up():
            cell = l.cell(ci); new = new_name(s, cell.name)
            if new in done: continue
            to = made.create_cell(new); done[new] = to
            for li, target in layer.items(): to.shapes(target).insert(cell.shapes(li))
            for i in cell.each_inst(): a = i.cell_inst; a.cell_index = done[new_name(s, i.cell.name)].cell_index(); to.insert(a)
    made.write(out + '/cells.gds'); json.dump(names, open(out + '/names.json', 'w'), indent=1)
    print(f'{len(layouts)} files, {sum(len(l.each_cell_bottom_up() and list(l.each_cell_bottom_up())) for l in layouts.values())} cells -> {len(done)} layout cells')
main()
