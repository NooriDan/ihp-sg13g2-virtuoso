"""sigma.py (make stat)
Every statistical variable of the kit alone at +1 sigma, in ngspice (IHP's files with that one gauss() replaced) and in Spectre (the converted
variable set to 1): same device, same sign, same size. Mismatch at m=1 and m=4. Also: Monte Carlo section without variation = typical corner."""
import os, re, subprocess, sys, shutil
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import compare as c
from conf import cadence, load, site, source
up, work = map(os.path.abspath, (site('IHP'), site('WORK') + '/run/sim')); W = work + '/sigma'; shutil.rmtree(W, ignore_errors=True); os.makedirs(W); os.chdir(W)
M = source(up, 'models') + '/'; INC = work + '/sp/models'; init = open(work + '/ng/.spiceinit').read() + 'set num_threads=1\n'
STAT = {'cornerMOSlv': 'mos_tt', 'cornerMOShv': 'mos_tt', 'cornerHBT': 'hbt_typ', 'cornerRES': 'res_typ', 'cornerCAP': 'cap_typ', 'cornerMOSCAP': 'moscap_tt', 'cornerDIO': 'dio_tt'}
def joined(f):
    L = []
    for l in open(M + f, encoding='latin-1').read().split('\n'):
        if l.lstrip().startswith('+') and L: L[-1] += ' ' + l.lstrip()[1:]
        else: L.append(l)
    return L
def gausses(l):                                                     # (start, end, name before '=', kind, arguments)
    for m in re.finditer(r'\b(a?gauss)\s*\(', l, re.I):
        d = 1; p = m.end(); a = ['']
        while d:
            ch = l[p]; d += {'(': 1, ')': -1}.get(ch, 0)
            if ch == ',' and d == 1: a.append('')
            elif d: a[-1] += ch
            p += 1
        yield m.start(), p, re.findall(r"(\w+)\s*=\s*[^=]*$", l[:m.start()])[-1].lower(), m[1].lower(), a
files = sorted(f for f in os.listdir(M) if f.endswith('.lib') and re.search(r'gauss\s*\(', open(M + f, encoding='latin-1').read(), re.I))
var = {}; text = {f: joined(f) for f in files}
def names(f):
    sub = None
    for n, l in enumerate(text[f]):
        if l.lstrip().startswith('*'): continue
        w = l.split()
        if w and w[0].lower() == '.subckt': sub = w[1].lower()
        elif w and w[0].lower() == '.ends': sub = None
        for s, e, k, kind, a in gausses(l):
            if f.endswith('_stat.lib'): v = 'pv_' + k.replace('mc_', '')
            elif w[0].lower().startswith('.'): v = f'mm_{sub}_{k}'
            else: v = f'mm_{sub}_{w[0].lower()}_{k}'
            yield n, s, e, v, kind, a
for f in files:
    for n, s, e, v, kind, a in names(f): var.setdefault(v, set()).add(f)
def write(d, v):
    """IHP's files with every gauss() at its nominal, the one of variable v at +1 sigma"""
    os.makedirs(d); [os.symlink(M + f, f'{d}/{f}') for f in os.listdir(M) if f not in files]
    for f in files:
        L = list(text[f])
        for n, s, e, k, kind, a in reversed(list(names(f))):
            one = '1' if k == v else '0'; nom, sg = a[0], a[1]; sw = a[2]
            r = f'(({nom})*(1+({sg})*{one}/({sw})))' if kind == 'gauss' else f'(({nom})+({sg})*{one}*({sw}))'
            L[n] = L[n][:s] + r + L[n][e:]
        open(f'{d}/{f}', 'w', encoding='latin-1').write('\n'.join(L))
# one instance of every device at the end bias of its first case
dev = {}
for d, p, (b0, b1) in c.C: dev.setdefault(d, (p, b1))
dev['npn13G2l_5t'] = ('nx=1 le=1u', (1.2, .9, 0, 0, 0)); dev['npn13G2v_5t'] = ('nx=1 le=1u', (2.0, .9, 0, 0, 0))
def bench(lang, mm, m):
    o = []
    for i, (d, (p, b)) in enumerate(dev.items()):
        p = re.sub(r'\bm=\d+', '', p); q = '' if not mm or 'mm_ok' not in ALL[d].lower() else ' mm_ok=1'
        if mm and m > 1 and 'm=' in ALL[d].lower(): q += f' m={m}'
        nd = [f'n{i}_{j}' for j in range(len(b))]
        o.append(f'x{i} {" ".join(nd)} {d} {p}{q}' if lang == 'ng' else f'x{i} ({" ".join(nd)}) {d} {p}{q}')
        for j, v in enumerate(b): ac = 1 if j == 0 else 0; o.append(f'v{i}_{j} n{i}_{j} 0 dc {v} ac {ac}' if lang == 'ng' else f'v{i}_{j} (n{i}_{j} 0) vsource dc={v} mag={ac}')
    return '\n'.join(o) + '\n'
ALL = {}
for f in sorted(os.listdir(M)):
    if f.endswith('.lib') and 'corner' not in f:
        for t in re.findall(r'^\.subckt.*?^\.ends', '\n'.join(l for l in joined(f) if not l.startswith('*')), re.I | re.M | re.S):
            if t.split()[1] not in ALL or 'mismatch' in f: ALL[t.split()[1]] = t
def ng(name, v, mode, m, secs=None):
    d = f'{W}/{name}'; write(d, v); open(d + '/.spiceinit', 'w').write(init)
    sec = lambda x: {'process': {'res_typ': 'res_stat', 'dio_tt': 'dio_tt_stat'}.get(x, x + '_stat'), 'mismatch': x if x == 'dio_tt' else x + '_mismatch', 'typ': x}[mode]
    t = '* s\n.param res_rpara=1\n' + ''.join(f'.lib {a}.lib {sec(s)}\n' for a, s in (secs or STAT).items()) + bench('ng', mode == 'mismatch', m) + '.options temp=27 reltol=1e-7 gmin=1e-15 abstol=1e-15 itl1=500\n.control\nset filetype=ascii\nset appendwrite\nop\nwrite r.raw\nac lin 1 1e8 1e8\nwrite r.raw\n.endc\n.end\n'
    open(d + '/a.cir', 'w').write(t)
    r = subprocess.run([site('NGSPICE', 'ngspice'), '-b', 'a.cir'], cwd=d, capture_output=True, text=True, errors='replace', timeout=90, env={**os.environ, 'HOME': d})
    try: a = [{c.key(k): x[0] for k, x in q.items()} for _, q in c.raw(d + '/r.raw')]; shutil.rmtree(d); return a
    except Exception as e: return print(name, 'ngspice failed', ' '.join((r.stdout + r.stderr)[-200:].split())) if name in ('t', 'p0', 'm0', 'q0') else None
pv = sorted(v for v in var if v[0] == 'p'); mm = sorted(v for v in var if v[0] == 'm')
job = [('t', None, 'typ', 1), ('p0', None, 'process', 1), ('m0', None, 'mismatch', 1), ('q0', None, 'mismatch', 4)] + [(f'p_{v}', v, 'process', 1) for v in pv] + [(f'm_{v}', v, 'mismatch', 1) for v in mm] + [(f'q_{v}', v, 'mismatch', 4) for v in mm]
with ThreadPoolExecutor(int(site('NG_JOBS', 16))) as ex: A = dict(zip([j[0] for j in job], ex.map(lambda j: ng(*j), job)))
inc = lambda s: f'simulator lang=spectre\ninclude "{INC}/sg13g2_va.scs"\n' + ''.join(f'include "{INC}/{a}.scs" section={s(x)}\n' for a, x in STAT.items())
opt = 'o options temp=27 tnom=27 reltol=1e-7 gmin=1e-15 iabstol=1e-15 save=selected\nsave ' + ' '.join(f'v{i}_{j}:p' for i, (d, (p, b)) in enumerate(dev.items()) for j in range(len(b))) + '\n'
an = lambda t: f'{t}d dc oppoint=no\n{t}a ac values=[1e8]\n'
decks = {'t': inc(lambda s: s) + bench('sp', False, 1) + opt + an('n')}
for k, vs, mode, m in (('p', pv, 0, 1), ('m', mm, 1, 1), ('q', mm, 1, 4)):
    decks[k] = inc(lambda s: s + '_mc') + bench('sp', mode, m) + opt + an('n') + ''.join(f'a{i} alter param={v} value=1\n' + an(f's{i}') + f'b{i} alter param={v} value=0\n' for i, v in enumerate(vs))
# the sections of sg13g2.scs, which designers use, against IHP's corners one by one
FIVE = {'tt': ('tt', 'typ', 'typ', 'tt'), 'ss': ('ss', 'wcs', 'wcs', 'ss'), 'ff': ('ff', 'bcs', 'bcs', 'ff'), 'sf': ('sf', 'typ', 'typ', 'tt'), 'fs': ('fs', 'typ', 'typ', 'tt')}
for p, (mos, hbt, pas, dio) in FIVE.items():
    decks['c_' + p] = f'simulator lang=spectre\ninclude "{INC}/sg13g2.scs" section={p}\n' + bench('sp', False, 1) + opt + an('n')
CORN = {p: {'cornerMOSlv': 'mos_' + a, 'cornerMOShv': 'mos_' + a, 'cornerHBT': 'hbt_' + b, 'cornerRES': 'res_' + r, 'cornerCAP': 'cap_' + r, 'cornerMOSCAP': 'moscap_tt', 'cornerDIO': 'dio_' + d} for p, (a, b, r, d) in FIVE.items()}
for n, t in decks.items(): open(f'{n}.scs', 'w').write(t)
cadence(f'cd {W}\necho {" ".join(decks)} | tr " " "\\n" | xargs -P {site("SPECTRE_JOBS", 3)} "-I@" spectre -64 +mt={site("SPECTRE_THREADS", 4)} -ahdlshipdbdir={work}/va @.scs -raw @.raw -format nutascii =log @.log > /dev/null', W + '/r.csh')
B = {}
for k, vs in (('t', []), ('p', pv), ('m', mm), ('q', mm)):
    try: r = [{c.key(a): x[0] for a, x in q.items()} for _, q in c.raw(k + '.raw')]
    except Exception as e: print(k, 'Spectre failed', subprocess.run(f'grep -A2 ERROR {k}.log | head -9', shell=True, capture_output=True, text=True).stdout); continue
    B[k if k == 't' else k + '0'] = r[:2]
    for i, v in enumerate(vs): B[f'{k}_{v}'] = r[2 + 2 * i:4 + 2 * i]
FAILED = []                                                          # what ends this test with an error
dn = list(dev); keys = [f'v{i}_{j}' for i, d in enumerate(dn) for j in range(len(dev[d][1]))]
def vec(r):                                                        # terminal currents and |i| at 100 MHz, each with the floor of the comparison
    return {(k, n): (abs(q[k]) if n else q[k].real, max(1e-9 if n else 5e-8, 1e-3 * max(abs(q[f"{k.split('_')[0]}_{j}"]) for j in range(5) if f"{k.split('_')[0]}_{j}" in q))) for n, q in enumerate(r) for k in keys if k in q}
def worst(a, b):
    a, b = vec(a), vec(b); return max((abs(a[k][0] - b[k][0]) / max(abs(a[k][0]), a[k][1]), k) for k in a)
nm = lambda k: dn[int(k[0][1:].split('_')[0])] + f' t{k[0].split("_")[1]} ' + ('ac' if k[1] else 'dc')
with ThreadPoolExecutor(5) as ex: CN = dict(zip(CORN, ex.map(lambda p: ng('c_' + p, None, 'typ', 1, CORN[p]), CORN)))
for p in CORN:
    try: q = [{c.key(a): x[0] for a, x in q.items()} for _, q in c.raw(f'c_{p}.raw')]
    except Exception as e: print('section', p, 'failed', subprocess.run(f'grep -A2 ERROR c_{p}.log | head -9', shell=True, capture_output=True, text=True).stdout); FAILED.append(p); continue
    if not CN[p]: FAILED.append(p)
    if CN[p]: x = worst(CN[p], q); FAILED += [p] if x[0] > (1e-3 if x[1][1] else 1e-4) else []; print(f'section {p} of sg13g2.scs against IHP\'s corners in ngspice: {x[0]:.1e} ({nm(x[1])})')
print('Spectre, Monte Carlo section without variation against typical: %.1e (%s)' % (lambda x: (x[0], nm(x[1])))(worst(B['t'], B['p0'])))
print('ngspice, the same: %.1e (%s)' % (lambda x: (x[0], nm(x[1])))(worst(A['t'], A['p0'])))
for k, vs, txt in (('p', pv, 'process'), ('m', mm, 'mismatch, m=1'), ('q', mm, 'mismatch, m=4')):
    a0, b0 = A[k + '0'], B.get(k + '0'); bad = []; mx = 0; act = 0; none = []
    if not a0 or not b0: FAILED.append(txt); continue
    if k == 'q':                                                   # IHP's HBT takes m for the mismatch only and stays one transistor; here m multiplies it
        hb = {x for i, d in enumerate(dn) if d.startswith('npn') for x in keys if x.startswith(f'v{i}_')}
        for r_ in {id(x): x for x in A.values() if x}.values():
            if r_ is A['q0'] or any(r_ is A.get(f'q_{v}') for v in vs):
                for q_ in r_:
                    for x in hb: q_[x] *= 4
        print('  (the HBT of ngspice times 4)')
    print(f'{txt}: nominal, ngspice against Spectre: %.1e (%s)' % (lambda x: (x[0], nm(x[1])))(worst(a0, b0)))
    for v in vs:
        a, b = A[f'{k}_{v}'], B[f'{k}_{v}']
        if not a: bad.append((9, v, 'no result')); continue
        e, q = worst(a, b); mx = max(mx, e); s, qs = worst(a0, a); sb, _ = worst(b0, b)
        if s > 1e-6: act += 1
        elif sb > 1e-6: bad.append((sb, v, 'only Spectre reacts'))
        else: none.append(v)
        va, vb, v0, w0 = vec(a), vec(b), vec(a0), vec(b0); da, db = va[qs][0] - v0[qs][0], vb[qs][0] - w0[qs][0]
        if s > 1e-6 and abs(db / da - 1) > .01 and abs(db - da) / max(abs(v0[qs][0]), v0[qs][1]) > 2e-5: bad.append((abs(db / da - 1), v, f'{nm(qs)} change {da:.3e} {db:.3e}'))
        elif e > (1e-3 if q[1] else 1e-4): bad.append((e, v, 'value ' + nm(q)))
    print(f'  {len(vs)} variables: {act} change a device in this bench, {len(none)} do not in either simulator; largest difference of a current at +1 sigma {mx:.1e}; {len(bad)} disagree')
    for x in sorted(bad, reverse=True)[:12]: print('   **', f'{x[0]:.1e}', *x[1:])
    if none: print('   no effect:', ' '.join(none)[:400])
    FAILED += [txt] if bad else []
print('FAIL  statistics: ' + ', '.join(FAILED) if FAILED else 'PASS  statistics'); sys.exit(bool(FAILED))
