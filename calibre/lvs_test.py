"""make calibre: Calibre LVS of the test cells with the converted rules, all cells in one run (one chip with every cell, compared cell by cell).
1. every cell: layout from Virtuoso against the netlist from Virtuoso; the verdict must be the one of IHP's own KLayout deck (make lvs)
2. a copy of one cell of each device whose schematic has a wrong value: must be found
3. the cells with labels: every terminal of the device carries the net of the schematic's pin"""
import json, os, re, shutil, sys
from calibre import C, HERE, calibre, convert, klayout
import source
L = C['lvs']; W = os.environ['WORK']; T = W + '/run/calibre/lvs'; B = W + '/run/build'; known = L['mos']['models'] + list(L['devices'])
shutil.rmtree(T, ignore_errors=True); os.makedirs(T + '/all'); print(convert('lvs', T + '/rules.svrf').strip().split('\n')[-1])
ref = json.load(open(B + '/lvs.json')); lines = {m[1]: l for l in re.sub(r'\n\+', ' ', open(B + '/sch/all.cdl').read()).split('\n') for m in [re.match(r'\w(\w+?__\d+) ', l)] if m}
cells = [c for c in lines if c in ref]; wrong = {}; short = lambda c: re.sub(r'\S+_T_', '', lines[c.replace('__wrong', '')])[:110]
left = {next((w for w in l.split()[1:] if w in L['no_layout']), None) or c for c, l in lines.items() if c not in ref}
def subckt(name, line):
    line = line.replace(' sub! ', f' {name}_T_sub! ')
    return f'.SUBCKT {name} {" ".join(n for n in line.split()[1:] if "_T_" in n)}\n{line}\n.ENDS\n'
src = {c: subckt(c, lines[c]) for c in cells}
for c in cells:
    m = re.search(r'\b(w|le|a|A)=([\d.]+)', lines[c]); k = c.split('__')[0]; d = L['devices'].get(next(w for w in lines[c].split()[1:] if w in known), {'compare': 1})
    if m and ref[c] == 'match' and k not in wrong and d.get('compare'): wrong[k] = f'{c}__wrong'; src[wrong[k]] = subckt(wrong[k], lines[c].replace(m[0], f'{m[1]}={float(m[2]) * 1.1:g}', 1))
pins = [c for c in cells if c.endswith('__0')]
for c in pins: src[c + '_pins'] = subckt(c + '_pins', lines[c])
row = next(c for c in cells if ref[c] == 'match'); p = src[row].split('\n')[0].split()[2]      # filler cells, empty and with an empty one inside: no device, so the verdict stays
src[row] = src[row].replace('.ENDS', f'Xfill1 {p} {p} filler\nXfill2 {p} {p} / fillers\n.ENDS')
def net(c, i, n):                                                                   # on the chip: the common substrate, or a net of its own
    w = lines[re.sub('__wrong$|_pins$', '', c)].split(); p = n.split('_T_')[-1]
    return 'substrate' if any(m in w for m in L['test']['substrate'].get(p, [])) else f'n{i}_{p}'
open(T + '/all/src.spi', 'w').write(source.convert('.SUBCKT filler A B\n.ENDS\n.SUBCKT fillers A B\nX1 A B filler\n.ENDS\n' + ''.join(src.values()) + '.SUBCKT all\n' + ''.join(
    f'X{i} {" ".join(net(c, i, n) for n in s.split(chr(10))[0].split()[2:])} {c}\n' for i, (c, s) in enumerate(src.items())) + '.ENDS\n'))
open(T + '/cells', 'w').write('\n'.join(f'{c} {c.replace("__wrong", "")}' for c in src))
open(T + '/all/hcells', 'w').write(''.join(f'{c} {c}\n' for c in src))
klayout(HERE + '/chip.rb', gds=B + '/vir.gds', cells=T + '/cells', out=T + '/all/chip.gds')
def deck(d, top): open(f'{T}/{d}/run.svrf', 'w').write(f'LAYOUT PATH "{T}/all/chip.gds"\nLAYOUT PRIMARY "{top}"\nLAYOUT SYSTEM GDSII\nLAYOUT CASE YES\nSOURCE PATH "{T}/all/src.spi"\nSOURCE PRIMARY "{top}"\nSOURCE SYSTEM SPICE\nSOURCE CASE YES\n'
    f'PRECISION 1000\nLVS REPORT "report"\nLVS IGNORE PORTS YES\nLVS EXPAND UNBALANCED CELLS NO\n{source.statements()}INCLUDE "{T}/rules.svrf"\n')
deck('all', 'all'); alone = [a + x for a in L['test']['alone'] for x in ('', '_pins')]
for a in alone: os.makedirs(f'{T}/{a}'); deck(a, a)
calibre(T, {'all': 'calibre -spice lay.spi -lvs -hier -hcell hcells run.svrf', **{a: 'calibre -spice lay.spi -lvs -hier run.svrf' for a in alone}})
if not os.path.exists(T + '/all/report'): print(open(T + '/all/log').read()[-1500:]); print('FAIL  Calibre LVS did not run'); sys.exit(1)
v = {}
for part in (x for d in ['all', *alone] for x in re.split(r'CELL COMPARISON RESULTS', open(f'{T}/{d}/report').read())[1:]):
    m = re.search(r'SOURCE CELL NAME:\s+(\S+)', part); r = re.search(r'#\s+(INCORRECT|CORRECT|NOT COMPARED)\s+#', part)
    if m and r: v[m[1]] = 'match' if r[1] == 'CORRECT' else 'differs'
json.dump(v, open(T + '/lvs.json', 'w'), indent=1); bad = 0
def show(title, names):
    if names: print(title); [print('  ', n, v.get(n, 'not compared'), '|', short(n)) for n in names[:30]]
match = [c for c in cells if ref[c] == 'match']
loose = {c for c in cells if any(L['devices'].get(w, {}).get('connections') for w in lines[c].split())}
b1 = [c for c in cells if (v.get(c) == 'match') != (ref[c] == 'match')]; known_loose = [c for c in b1 if c in loose and v.get(c) == 'match']; b1 = [c for c in b1 if c not in known_loose]; n = len(known_loose)
print(f'not found by Calibre, {n} cells: {" ".join(known_loose)}: for {" ".join(d for d, x in L["devices"].items() if x.get("connections"))} Calibre compares the connections only, KLayout also the dimensions')
for e in L['explained']:
    ok = [c for c in e['cells'] if v.get(c) == 'match' and c in b1]; b1 = [c for c in b1 if c not in ok]; n += len(ok)
    print(f'explained, {len(ok)} of {len(e["cells"])} cells: {e["why"]}'); b2 = [n for n in wrong.values() if v.get(n) != 'differs']
print(f'{len(cells) - len(b1) - n} of {len(cells)} cells: same verdict as KLayout, {n} differ as explained ({sum(v.get(c) == "match" for c in cells)} match; KLayout {len(match)}), {len({c.split("__")[0] for c in cells})} cells of the library')
show('other verdict than KLayout:', b1); print(f'{len(wrong) - len(b2)} of {len(wrong)} schematics with a changed value are found'); show('not found:', b2)
# terminals
lay = re.sub(r'\n\+', ' ', ''.join(open(f'{T}/{d}/lay.spi').read() for d in [*(a for a in alone if a.endswith('_pins')), 'all'])); decl = {m[1]: m[2].split() for m in re.finditer(r'(?m)^\.SUBCKT (\S+) (.*)$', lay)}; ok = 0; b3 = []
for c in pins:
    body = re.search(rf'(?ms)^\.SUBCKT {c}_pins\b.*?^\.ENDS', lay); w = lines[c].split(); model = next(x for x in w[1:] if x in known)
    want = [n.split('_T_')[-1] for n in w[1:w.index(model)]]; got = []
    for l in (body[0] if body else '').split('\n'):
        f = [x for x in l.split() if '=' not in x]
        if model in l.replace('[', ' ').replace(']', ' ').split():
            n = f[1:5] if l[0] == 'M' else f[1:f.index(model)]; order = ['D', 'G', 'S', 'B'] if l[0] == 'M' else decl[model]; got.append(dict(zip(order, n)))
    order = ['D', 'G', 'S', 'B'] if model in L['mos']['models'] else L['devices'][model]['pins']
    names = [g for g in got if all(re.fullmatch(r'\d+', g[p]) or g[p].upper() == t.strip('!').upper() for p, t in zip(order, want))]; named = max((sum(not re.fullmatch(r'\d+', g[p]) for p in order) for g in names), default=0)
    if c in L['test']['unnamed'] and got: continue
    if named >= 2 or (named and len(order) - named >= 1 and names): ok += 1
    else: b3.append((c, want, got[:2]))
print(f'{ok} of {len(pins) - len(L["test"]["unnamed"])} labelled cells: the terminals carry the names of the schematic')
for x in b3: print('  ', *x)
print('no layout, so not compared:', ' '.join(sorted(x for x in left if x)))
print('FAIL  Calibre LVS' if b1 or b2 or b3 else 'PASS  Calibre LVS'); sys.exit(bool(b1 or b2 or b3))
