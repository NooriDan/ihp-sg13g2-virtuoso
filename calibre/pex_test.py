"""make pex: Quantus extraction of structures whose resistance and capacitance follow from the layer stack IHP publishes (config/calibre.toml, [pex]).
1. a chain on every contact layer: sheet resistance of the lower conductor, and of the upper one with two contacts in series
2. wires of two widths over the substrate and over the conductor below: the capacitance per area, from two widths and two lengths, so that
   the edges and the ends cancel
3. a MIM capacitor: its capacitance is in the device model, so the extraction adds the edges only
4. the types agree: resistance only has no capacitance, capacitance only no resistance, and both together give the same totals
python3 calibre/pex_test.py [corner ...]"""
import os, re, sys
from calibre import HERE, UP, klayout
import pex, stack
from conf import LIB
P = pex.P; Q = P['test']; T = pex.WORK + '/run/calibre/pex'; EPS = 8.854           # aF/um
LAYER = {(w[0], w[1]): w[2:4] for w in (l.split() for l in open(pex.WORK + '/run/build/' + LIB + f'/{LIB}.layermap')) if len(w) == 4 and w[0] != '#'}
metals = [m for m in P['layers'] if m.startswith(('Metal', 'TopMetal'))]; shapes = []; want = {}; names = {}; x = 0.0
def box(l, *b): shapes.append(f'box {" ".join(LAYER[l, "drawing"])} {" ".join(f"{v:.3f}" for v in b)}')
def text(l, x, y, n): shapes.append(f'text {" ".join(LAYER[l, "text"])} {x:.3f} {y:.3f} {n}')
def corner(name):
    """sheet resistances, contact resistances and capacitances per area of a corner, from the ITF"""
    layers, vias = stack.read(f'{UP}/{P["corners"][name]}'); z = {n: (h, h + v['THICKNESS']) for k, n, h, v in layers if k == 'CONDUCTOR'}
    die = [(h, h + v['THICKNESS'], v['ER']) for k, n, h, v in layers if k == 'DIELECTRIC']; low = z['Activ'][0]
    area = lambda a, b: EPS / sum(max(0, min(t, b) - max(h, a)) / e for h, t, e in die)
    r = {n: v['RPSQ'] for k, n, h, v in layers if k == 'CONDUCTOR'}; via = {n: v['RPV'] for k, n, v in vias}
    return r, via, {m: area(low, z[m][0]) for m in metals}, {(a, b): area(z[a][1], z[b][0]) for a, b in zip(metals, metals[1:])}
ITF = {c: corner(c) for c in P['corners']}; L, G = Q['length'], Q['gap']; y = 0.0; ENDS = {'': L, '_short': L / 2}
size = {n: v['AREA'] ** .5 for k, n, v in stack.read(f'{UP}/{P["corners"]["typ"]}')[1]}
chains = dict(zip([c for c in P['contacts'] if not c.startswith('Cont')], zip(metals, metals[1:])))
for m in metals:                                                            # 2: over the substrate, two widths
    for k in ('narrow', 'wide'):
        for e, l in ENDS.items(): box(m, 0, y, l, y + Q[k]); text(m, 1, y + 1, f'{m}_{k}{e}'); y += Q[k] + G
for a, b in zip(metals, metals[1:]):                                        # 2: over the conductor below
    for k in ('narrow', 'wide'):
        for e, l in ENDS.items(): box(a, -G / 2, y - G / 2, l + G / 2, y + Q[k] + G / 2); text(a, -G / 2 + 1, y, f'{a}_{b}_{k}{e}_low'); box(b, 0, y, l, y + Q[k]); text(b, 1, y + 1, f'{a}_{b}_{k}{e}'); y += Q[k] + 2 * G
for v, (a, b) in chains.items():      # 1: chains with one contact at each step
    s = size[v]; w, wide = Q['step'], Q['strip']
    for i in range(Q['links'] + 1):                                         # step i goes on the lower conductor for even i, on the upper one for odd i
        box(b if i % 2 else a, i * w - (1 if i else 0), y, (i + 1) * w + 1, y + wide)
        if i: box(v, i * w - s / 2, y + (wide - s) / 2, i * w + s / 2, y + (wide + s) / 2)
    text(a, 1, y + 1, v + '_chain'); y += G
s = Q['mim']; box('Metal5', -1, y - 1, s + 1, y + s + 1); text('Metal5', -0.5, y - 0.5, 'mim_low'); box('MIM', 0, y, s, y + s); box('TopMetal1', 0, y, s, y + s); text('TopMetal1', 1, y + 1, 'mim_up')      # 3: a MIM capacitor
v = size['TopVia1']; [box('TopVia1', 2 + 2 * i, y + 2 + 2 * j, 2 + 2 * i + v, y + 2 + 2 * j + v) for i in range(s // 2 - 2) for j in range(s // 2 - 2)]; y += s + G
box('Activ', 0, y, 10, y + 10); box('pSD', -1, y - 1, 11, y + 11); box('Metal1', 0, y, 10, y + 10); text('Metal1', 1, y + 1, P['ground'])
c = size['Cont']; [box('Cont', 2 + i, y + 2 + j, 2 + i + c, y + 2 + j + c) for i in range(6) for j in range(6)]
box('Activ', 30, y, 32, y + 1); box('GatPoly', 30.935, y - 0.4, 31.065, y + 1.4)          # LVS needs a device on both sides to start: one transistor
os.makedirs(T, exist_ok=True); open(T + '/shapes', 'w').write('\n'.join(shapes) + '\n')
klayout(HERE + '/drawing.rb', list=T + '/shapes', top='structures', out=T + '/structures.gds')
pex.lvs(T + '/run', T + '/structures.gds', 'structures', f'.SUBCKT structures\nMM0 d g s {P["ground"]} sg13_lv_nmos w=1u l=0.13u\n.ENDS\n')
def read(f):
    """resistances [(net, layer, ohm)] and capacitances {(net, net): aF} of a netlist of Quantus"""
    t = re.sub(r'\n\+', ' ', open(f).read()); rs = []
    for l in t.split('\n'):
        w = l.split()
        if l[:1] in ('R', 'r') and len(w) > 3: rs.append((re.split(r'[#:]', w[1])[0], (re.search(r'\$\s*\[?(\w+)', l) or [0, '?'])[1], float(w[3])))
    return rs, pex.caps(t)
if __name__ == '__main__':
    bad = 0
    def check(what, got, ref, tol):
        global bad
        e = got / ref - 1; ok = abs(e) <= tol; bad += not ok; print(f'  {"ok  " if ok else "FAIL"} {what:34s} {got:10.4g} {ref:10.4g} {100 * e:+7.2f} %')
    for c in sys.argv[1:] or P['corners']:
        f = pex.extract(T + '/run', 'structures', Q['types'], c, 'layout'); r, via, sub, over = ITF[c]
        if len(f) != len(Q['types']): print(f'  no netlist of {c}: {sorted(set(Q["types"]) - set(f))}, see {T}/run'); bad += 1; continue
        d = {k: read(v) for k, v in f.items()}; R = {}; print(f'== corner {c}: extracted, from the stack')
        for n, l, v in d['r'][0]: R.setdefault((n, l), []).append(v)
        for v, (a, b) in chains.items():                                    # the middle value: the first and the last strip are shorter or have one contact
            for m, ref in ((a, r[a] * Q['step'] / Q['strip']), (b, r[b] * Q['step'] / Q['strip'] + 2 * via[v])):
                x = sorted(R.get((v + '_chain', m), []))
                if x: check(f'ohm, one step on {m}' + (f' with two {v}' if m == b else ''), x[len(x) // 2], ref, Q['resistance'])
                else: print(f'  FAIL no resistance of {m} in the chain of {v}'); bad += 1
        tot = lambda cs, n, o=None: sum(v for k, v in cs.items() if n in k and (o is None or o in k))
        area = lambda c: (c('wide') - c('narrow') - c('wide_short') + c('narrow_short')) / (L / 2) / (Q['wide'] - Q['narrow'])
        for m in metals: check(f'aF/um2 {m} to substrate', area(lambda k: tot(d['c'][1], f'{m}_{k}')), sub[m], Q['capacitance'])
        for a, b in over: check(f'aF/um2 {a} to {b}', area(lambda k: tot(d['c'][1], f'{a}_{b}_{k}', f'{a}_{b}_{k}_low')), over[a, b], Q['capacitance'])
        got = tot(d['c'][1], 'mim_up', 'mim_low') / over['Metal5', 'TopMetal1'] / Q['mim'] ** 2; ok = got <= Q['plate'] and all(tot(d['c'][1], n, P['ground']) > 0 for n in ('mim_up', 'mim_low')); bad += not ok      # both plates must be there
        print(f'  {"ok  " if ok else "FAIL"} MIM capacitor: beside the device the extraction adds {100 * got:.1f} % of the capacitance between its two metals (limit {100 * Q["plate"]:.0f} %)')
        print('  R only: %d R, %d C;  C only: %d R, %d C;  C to ground: %d R, %d C;  RC: %d R, %d C' % tuple(len(x) for k in ('r', 'c', 'cg', 'rc') for x in d[k]))
        if d['r'][1] or d['c'][0] or d['cg'][0] or not all((d['r'][0], d['c'][1], d['cg'][1], d['rc'][0], d['rc'][1])): print('  FAIL a type holds what it should not, or lacks what it should hold'); bad += 1
        check('all R, RC against R only', sum(v for *_, v in d['rc'][0]), sum(v for *_, v in d['r'][0]), Q['resistance']); check('all C, RC against C only', sum(d['rc'][1].values()), sum(d['c'][1].values()), Q['capacitance'])
    print('FAIL  extraction' if bad else 'PASS  extraction'); sys.exit(bool(bad))
