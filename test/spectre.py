#!/usr/bin/env python3
"""Every device of the netlisted schematics next to an instance written here by hand, same voltages: terminal currents at DC and 100 MHz must be equal."""
import json, os, re, subprocess, sys
P0 = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [P0 + '/gen', P0 + '/sim']
from conf import KIT, LIB, cadence, load, site
W = os.path.abspath(site('WORK')); R = W + '/run/build/spec'; ADE = load('models')['ade']
from devices import DEVICES, FIXED, EXTRA; import compare as c
P = json.load(open(W + '/params.json'))['pcells']
cases = {}
for m in re.finditer(r'^\("([^"]+)" "([^"]+)" \((.*)\)\)$', open(W + '/gen/cases.il').read(), re.M):
    p = {x['name']: x['default'] for x in P[DEVICES[m[2]]]} if m[2] in DEVICES else {}
    p.update({a: d for a, _, d, _ in EXTRA.get(m[2], [])}); p.update({a: (b.strip('"') if b[0] == '"' else {'t': True, 'nil': False}.get(b) if b in ('t', 'nil') else int(b)) for a, _, b in re.findall(r'\("([^"]+)" "([^"]+)" ("[^"]*"|\S+?)\)', m[3])}); cases[m[1]] = (m[2], p)
def n(v):
    if isinstance(v, (int, float)): return float(v)
    m = re.fullmatch(r'([-0-9.e]+?)([afpnumkMG]?)', v); return float(m[1]) * dict(zip('afpnumkMG', (1e-18, 1e-15, 1e-12, 1e-9, 1e-6, 1e-3, 1e3, 1e6, 1e9))).get(m[2], 1)
X = load('netlist_cases')
def bias(cell):
    v = dict(X['bias']['default'])
    for part, x in X['bias']['names_with'].items(): v.update(x if part in cell else {})
    return v
def hand(cell, p):
    """(terminals in the order of the subcircuit, subcircuit and parameters): written from IHP's ngspice subcircuits, not from the netlister's table"""
    g = lambda k: n(p[k]); w, l = (g(k) if k in p and re.match(r'[\d.]', str(p[k])) else 0 for k in 'wl'); wl = f'w={w:.10g} l={l:.10g}'; m = int(n(p.get('m', 1)))
    if 'mos' in cell and 'cap' not in cell and 'cl' not in cell: return 'D G S B', f"{cell.replace('_rf', '')} {wl} ng={p['ng']} m={m}" + (' rfmode=1' if '_rf_' in cell else '')
    if cell in ('rsil', 'rppd', 'rhigh'):
        s = int(p['NumberOfSegments']); ser = p['SegmentConnection'] == 'Serial'
        return 'PLUS MINUS sub!', f"{cell} w={w:.10g} l={l * (s if ser else 1):.10g} m={m * (1 if ser else s)}" + ('' if cell == 'rsil' else f" b={p['b']}")
    if cell.startswith('cap_cmom'): return 'PLUS MINUS', f"{cell} {wl} mmin={p['mmin']} mmax={p['mmax']} subblock={int(bool(p['subblock']))} m={m}" + (f" feed={['none', 'same', 'double'].index(p['feed'])}" if cell[-1] == 'i' else '')
    if cell == 'cap_cmim': return 'PLUS MINUS', f'{cell} {wl} m={m}'
    if cell == 'cap_rfcmim': return 'PLUS MINUS BN', f"{cell} {wl} wfeed={g('wfeed'):.10g} m={m}"
    if cell == 'cap_cpara': return 'PLUS MINUS', f"cparasitic c={g('C'):.10g}"
    if cell.startswith('npn'): return 'C B E S' + (' T' if '5t' in cell else ''), f"{cell} nx={p['Nx']} m={m}" + ('' if cell.startswith('npn13G2_') or cell == 'npn13G2' else f" le={g('le'):.10g}")
    if cell == 'pnpMPA': return 'C B E', f'pnpMPA a={w * l:.10g} p={2 * (w + l):.10g} m={m}'
    if 'antenna' in cell: return 'PLUS MINUS', f'{cell} {wl}'
    if cell == 'schottky_nbl1': return 'PLUS MINUS TIE', f"{cell} nx={p['Nx']} ny={p['Ny']} m={m}"
    if cell in ('ptap1', 'ntap1'): return 'TIE ' + ('SUB' if cell[0] == 'p' else 'WELL'), f'{cell} r={1 / (w * l / 9.8e-10 + 2 * (w + l) / 9.8e-4):.12g}'
    if cell.endswith('tap1_ring'): a = w + l - 2 * g('rw'); return 'TIE ' + ('SUB' if cell[0] == 'p' else 'WELL'), f"{cell[:5]} r={1 / (2 * g('rw') * a / 9.8e-10 + 8 * a / 9.8e-4):.12g}"
    if cell == 'isolbox': return 'ISOSUB NWELL SUB', f'{cell} {wl}'
    if cell == 'sg13_svaricap': return 'G1 W G2 sub!', f"sg13_hv_svaricap {wl} nx={p['Nx']}"
    if cell.startswith('moscap'): return 'G ' + ('SUB' if cell[-1] == 'n' else 'NW'), f'sg13_{cell} {wl} m={m}'
    if cell.startswith('diodev'): return 'VDD PAD VSS', f'{cell} m={m}'
    if cell.startswith('nmoscl'): return 'VDD VSS', f'{cell} m={m}'
dflt = lambda cell, **k: (cell, {**({x['name']: x['default'] for x in P[DEVICES[cell]]} if cell in DEVICES else {a: d for a, _, d, _ in EXTRA[cell]}), 'm': 1, **k})
more = {x['name']: dflt(x['cell'], **{**x['set'], **x.get('is', {})}) for x in X['case']}
more['child'] = dflt(X['child']['cell'], w=X['child']['wn'], l=X['child']['l']); fail = []
decks = {}
for top, cs in (('lvsall', cases), ('spmore', more)):
    f = subprocess.run(f'find {R} -path "*{top}*" -name netlist -type f -not -path "*/ihnl/*"', shell=True, capture_output=True, text=True).stdout.split()
    if not f: print(top, 'no netlist'); fail.append(top); continue
    t = open(f[0]).read(); t = re.sub(r'\\\n\s*', ' ', t); drop = []
    keep = []
    for l in t.split('\n'):
        k = re.match(r'\s*(?:// )?(\S+) \(.*\)\s+(' + '|'.join(X['compare']['without_model']) + r')\b', l)
        (drop if k else keep).append(l)
    print(top, 'netlisted lines', len(keep), '| without a model:', len(drop), '| e.g.', next((x for x in keep if '(' in x and '//' not in x), ''))
    o = ['simulator lang=spectre', f'include "{W}/run/build/{LIB}/models/{ADE["library"]}.scs" section={ADE["sections"][0]}', 'parameters ' + ' '.join(f'{k}={v}' for k, v in X['variables'].items())] + keep + ['vsub (sub! 0) vsource dc=-0.1 mag=0.7']
    nets = set(re.findall(r'[\w!]+', '\n'.join(keep))); sv = []; miss = []
    for name, (cell, p) in cs.items():
        h = hand(cell, p)
        if not h: continue
        term, call = h; b = bias(cell); ns = []
        for i, x in enumerate(term.split()):
            if x == 'sub!': ns.append(x); continue
            net = f'{name}_T_{x}'
            if net not in nets: miss.append(net); continue
            ns.append(f'h_{net}')
            for a in ('', 'h_'): o.append(f'v_{a}{net} ({a}{net} 0) vsource dc={b[x]} mag={1 + .3 * i:.1f}'); sv.append(f'v_{a}{net}:p')
        o.append(f'h_{name} ({" ".join(ns)}) {call}')
    o += ['o options reltol=1e-6 gmin=1e-15 iabstol=1e-15 save=selected', 'save ' + ' \\\n '.join(sv), 'd dc oppoint=no', f'a ac values=[{X["compare"]["frequency"]:g}]']
    open(f'{R}/{top}.scs', 'w').write('\n'.join(o) + '\n'); decks[top] = (sv, miss, cs)
cadence(f'cd {R}\necho ' + ' '.join(decks) + f" | tr ' ' '\\n' | xargs -P {site('SPECTRE_JOBS', 3)} '-I@' spectre -64 +mt={site('SPECTRE_THREADS', 4)} -ahdlshipdbdir={W}/run/sim/va @.scs -raw @.raw -format nutascii =log @.log > /dev/null", R + '/s.csh')
for top, (sv, miss, cs) in decks.items():
    try: r = [{c.key(k): v[0] for k, v in q.items()} for _, q in c.raw(f'{R}/{top}.raw')]
    except Exception: print(top, subprocess.run(f'grep -A2 "ERROR" {R}/{top}.log | head -20', shell=True, capture_output=True, text=True).stdout); fail.append(top); continue
    bad = {}; live = 0; key = lambda s: c.key(s)
    for s in sv:
        if s.startswith('v_h_'): continue
        net = s[2:]; h = 'v_h_' + net; name = net.split('_T_')[0]
        for q in r:
            ks = [k for k in q if k in (s, s[:-2], c.key(s))], [k for k in q if k in (h, h[:-2], c.key(h))]
            a, b = q[ks[0][0]], q[ks[1][0]]; pk = max([abs(v) for k, v in q.items() if k.startswith(f'v_h_{name}_T_')] + [1e-12]); live += abs(a) > 1e-9
            e = abs(a - b) / max(abs(b), 1e-6 * pk, 1e-13)
            if e > X['compare']['limit']: bad.setdefault(name, []).append((round(e, 7), net.split('_T_')[1], a, b))
    print(f'{top}: {len({s[2:].split("_T_")[0] for s in sv if not s.startswith("v_h_")})} devices, {len(sv) // 2} terminals x (DC, 100 MHz), {live} currents above 1 nA; differ from the hand-written instance: {len(bad)}; terminals not found: {len(miss)} {miss[:4]}')
    for k, v in list(bad.items())[:12]: print('   **', k, cs[k][0], max(v))
    if bad or miss or not live: fail.append(top)
print('FAIL  netlists: ' + ', '.join(fail) if fail else 'PASS  netlists'); sys.exit(bool(fail))
