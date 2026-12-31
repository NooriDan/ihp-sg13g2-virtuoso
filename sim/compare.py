"""compare.py gen <IHP checkout> <osdi folder> <work>   write the same circuits for ngspice and Spectre
   compare.py cmp <work>                                compare OP, DC sweep, AC (every terminal) and transient; prints what is out of tolerance
Every terminal of every device has its own source: V = b0 + x*(b1-b0). x is swept 0..1 (DC), held at 1 (OP, AC) and pulsed (transient)."""
import sys, os, json, math, re
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../gen'))
from conf import load, source
D = load('device_cases'); LIM = D['tolerance']; TNOM = D['run']['tnom']
C = [(x['device'], x['params'], (tuple(x['at0']), tuple(x['at1']))) for x in D['cases']['list']]     # name, parameters, bias at x=0 and x=1
FAM = [(f['file'], f['section'], tuple(f['devices'])) for f in D['family']]
RUNS = [(r['tag'], r['temperature'], {**D['typical'], **r['sections']}) for r in D['corner']]
def gen(up, osdi, w, va='sg13g2_va.scs'):
    M = os.path.abspath(source(up, 'models')); os.makedirs(f'{w}/ng', exist_ok=True); os.makedirs(f'{w}/sp', exist_ok=True)
    open(f'{w}/ng/.spiceinit', 'w').write('* as IHP ships it, and one thread\nset num_threads=1\n' + ''.join(f'osdi {os.path.abspath(osdi)}/{o}.osdi\n' for o in D['run']['osdi']))
    for tag, T, sec in RUNS:
        s = [f'// {tag}', 'simulator lang=spectre', f'include "models/{va}"']; sv = []
        for f, fam, _ in FAM: s.append(f'include "models/{f[:-4]}.scs" section={fam}_{sec[fam]}')
        s += ['vx (x 0) vsource dc=1 type=sine sinedc=0.5 ampl=0.5 freq=500M sinephase=-90'] + [f'va{k} (a{k} 0) vsource dc=0 mag=0' for k in range(5)]
        for i, (d, p, (b0, b1)) in enumerate(C):
            lib = next(((f, fam) for f, fam, pre in FAM if d.startswith(pre)))
            n = [f'* {tag} {d}', '.param res_rpara=1', f'.lib {M}/{lib[0]} {lib[1]}_{sec[lib[1]]}', 'vx x 0 dc 1 sin(0.5 0.5 500meg 0 0 -90)'] + [f'va{k} a{k} 0 dc 0 ac 0' for k in range(len(b0))]
            for j, (u, v) in enumerate(zip(b0, b1)):              # v measures the current into the terminal; its polarity is reversed, hence -u
                g = v - u; t = f'{i}_{j}'; sv.append(f'v{t}')
                n += [f'v{t} q{t} n{t} dc {-u:.9g}', f'e{t} q{t} r{t} x 0 {g:.9g}', f'eac{t} r{t} 0 a{j} 0 1']
                s += [f'v{t} (q{t} n{t}) vsource dc={-u:.9g}', f'e{t} (q{t} r{t} x 0) vcvs gain={g:.9g}', f'eac{t} (r{t} 0 a{j} 0) vcvs gain=1']
            nn = ' '.join(f'n{i}_{j}' for j in range(len(b0))); r = f'{tag}-{i}.raw'
            n.append(f'xd{i} {nn} {d} {p}'); s.append(f'd{i} ({nn}) {d} {p}')
            n += [f'.options temp={T} reltol=1e-6 abstol={"1e-12 vntol=1e-6" if "svar" in d else "1e-14 vntol=1e-8"} gmin=1e-12 method={"trap" if d == "isolbox" else "gear"} itl1=500', '.control', 'set filetype=ascii', 'set appendwrite', 'save ' + ' '.join(f'i(v{i}_{j})' for j in range(len(b0))),
                  'dc vx 0 1 0.05', f'write {r}']
            for k in range(len(b0)): n += [f'alter va{k} ac=1', 'ac dec 1 1e6 1e11', f'write {r}', f'alter va{k} ac=0']
            open(f'{w}/ng/{tag}-{i}.cir', 'w').write('\n'.join(n + ['alter vx dc=0', 'tran 5p 4n 0 5p', f'write {r}', 'tran 2.5p 4n 0 2.5p', f'write {r}', '.endc', '.end']) + '\n')
        s += [f'o options temp={T} tnom={TNOM} reltol=1e-6 iabstol=1e-15 vabstol=1e-9 gmin=1e-12 save=selected rawfmt=nutascii', 'save ' + ' '.join(f'{x}:p' for x in sv), 'dc0 dc dev=vx param=dc start=0 stop=1 step=0.05']
        for k in range(5): s += [f'on{k} alter dev=va{k} param=mag value=1', f'ac{k} ac start=1e6 stop=1e11 dec=1', f'off{k} alter dev=va{k} param=mag value=0']
        s += ['tr tran stop=4n maxstep=5p method=gear2only']
        open(f'{w}/sp/{tag}.scs', 'w').write('\n'.join(s) + '\n')
    print(len(C), 'devices x', len(RUNS), 'runs')
def why(i, kind, tag, e, skipped):
    """the reason (config: [[explained]]) a result outside the tolerance is not an error of the port, or None. Every one is counted and printed."""
    d, p, (b0, b1) = C[i]
    for x in D['explained']:
        if (kind == x['analysis'] and re.match(x['device'], d) and x.get('params', '') in p and e < x.get('below', math.inf) and x.get('at0', list(b0)) == list(b0) and x.get('at1', list(b1)) == list(b1)
                and len(skipped.get(i, [])) >= x.get('unstable_runs', 0)): return x['reason']
def raw(f):
    """nutascii (both simulators): [(plot name, {signal: [values]})]"""
    r = []; L = open(f, errors='replace').read().split('\n'); i = 0
    while i < len(L):
        l = L[i]
        if l.startswith('Plotname:'): name = l[9:].strip()
        elif l.startswith('No. Variables:'): nv = int(l.split(':')[1])
        elif l.startswith('No. Points:'): np = int(l.split(':')[1])
        elif l.startswith('Variables:'):
            vs = []; t = l[10:].strip()
            if t: vs.append(t.split()[1])
            while len(vs) < nv: i += 1; vs.append(L[i].split()[1])
        elif l.startswith('Values:'):
            tok = ' '.join(L[i:i + 1])[7:].split(); i += 1
            while len(tok) < np * (nv + 1) and i < len(L): tok += L[i].split(); i += 1
            f_ = (lambda x: complex(*map(float, x.split(',')))) if ',' in tok[1] else float
            d = {v: [f_(tok[p * (nv + 1) + 1 + k]) for p in range(np)] for k, v in enumerate(vs)}; r.append((name, d)); continue
        i += 1
    return r
def key(s): return re.sub(r'^i\((.*)\)$', r'\1', s.lower()).replace(':p', '').replace('#branch', '')
def interp(x, X, Y):
    import bisect
    i = min(max(bisect.bisect_left(X, x), 1), len(X) - 1); return Y[i] if X[i] == X[i - 1] else Y[i - 1] + (Y[i] - Y[i - 1]) * (x - X[i - 1]) / (X[i] - X[i - 1])
def cmp(w):
    res = {}; skipped = {}; noac = set(); lost = []
    for tag, T, _ in RUNS:
        try: b = [p for p in raw(f'{w}/sp/{tag}.raw') if 'sens' not in p[0]]
        except (FileNotFoundError, ValueError) as e: print(tag, 'no Spectre result', e); lost.append(tag); continue
        if len(b) != 7: print(tag, 'Spectre analyses', [p[0] for p in b]); lost.append(tag); continue
        b = [{key(k): v for k, v in q.items()} for _, q in b]
        for i, (d, p, (b0, b1)) in enumerate(C):
            N = len(b0); hot = d.startswith('npn13G2') and 'selft=0' not in p and '5t' not in d
            if hot and T != 27: continue
            try: a = raw(f'{w}/ng/{tag}-{i}.raw')
            except (FileNotFoundError, ValueError): a = []
            if len(a) != N + 3: res[(i, tag)] = {k: (9, f'ngspice: {len(a)} of {N + 3} analyses') for k in ('op', 'dc', 'ac', 'tran')}; continue
            for idx in range(N + 2):
                kind = 'dc' if idx == 0 else 'ac' if idx <= N else 'tran'; A = {key(k): v for k, v in a[idx][1].items()}; Bq = b[6 if kind == 'tran' else idx]
                if kind == 'ac' and (hot or '5t' in d): noac.add(i); continue
                ax, bx = list(A)[0], list(Bq)[0]; pr = [(A.get(f'v{i}_{j}'), Bq.get(f'v{i}_{j}')) for j in range(N)]
                if any(x is None or y is None for x, y in pr): res.setdefault((i, tag), {})[kind] = (9, 'missing'); continue
                peak = max(max(map(abs, x)) for x, _ in pr); worst = (0, ''); self_ = 0
                for j, (x, y) in enumerate(pr):
                    if kind == 'tran':
                        ts = [k * 5e-11 for k in range(4, 80)]; ta = [q.real for q in A[ax]]; tb = [q.real for q in Bq[bx]]   # at fixed times
                        A2 = {key(k): v for k, v in a[N + 2][1].items()}; t2 = [q.real for q in A2[ax]]
                        Y = [interp(t, tb, y) for t in ts]; x = [interp(t, ta, x) for t in ts]; self_ = max(self_, max(abs(interp(t, t2, A2[f'v{i}_{j}']) - q) for t, q in zip(ts, x)) / max(peak, 1e-9)); ref = [max(peak, 1e-9)] * len(x)
                    else:
                        Y = y; fl = 5e-8 if kind == 'dc' else 1e-9   # 5e-8 * 1e-4: a difference under 5 pA is the solver's gmin, not the model
                        ref = [max(abs(q), 1e-3 * max(abs(z[0][k]) for z in pr), fl) for k, q in enumerate(x)]
                    for k, (q, z) in enumerate(zip(x, Y)):
                        e = abs(q - z) / ref[k]
                        if e > worst[0]: worst = (e, f't{j} {abs(q):.4g}/{abs(z):.4g} at {k}')
                    if kind == 'dc':
                        o = abs(x[-1] - Y[-1]) / ref[-1]; r_ = res.setdefault((i, tag), {}); r_['op'] = max(r_.get('op', (0, '')), (o, f't{j} {x[-1]:.5g}/{Y[-1]:.5g}'))
                if self_ > D['run']['ngspice_unstable']: skipped.setdefault(i, []).append((tag, self_)); continue
                q = res.setdefault((i, tag), {}); q[kind] = max(q.get(kind, (0, '')), worst)
    tab = {}
    for (i, tag), r in res.items():
        for k, v in r.items():
            t = tab.setdefault((i, k), [0, '', '']); 
            if v[0] >= t[0]: tab[(i, k)] = [v[0], tag, v[1]]
    n = {'match': 0, 'match, transient not verified': 0, 'match, AC not verified': 0, 'explained': 0, 'OUT': 0}; notes = []
    for i, (d, p, b) in enumerate(C):
        state = 'match'; txt = []
        runs = [t for t, T, _ in RUNS if (i, t) in res]
        if not runs: state = 'OUT'; txt.append('no result')
        for t in runs:
            for k, v in res[(i, t)].items():
                if v[0] <= LIM[k]: continue
                w_ = why(i, k, t, v[0], skipped)
                if w_: state = 'explained' if state == 'match' else state; notes.append((w_, i, k, t, v[0]))
                else: state = 'OUT'; txt.append(f'{k} {t} {v[0]:.1e} {v[1]}')
        sk = [t for t, _ in skipped.get(i, [])]
        if state == 'match' and len(sk) == len(runs): state = 'match, transient not verified'
        elif state == 'match' and i in noac: state = 'match, AC not verified'
        n[state] += 1; r = [tab.get((i, k), [float('nan')]) for k in LIM]
        print(('** ' if state == 'OUT' else '   ') + f'{i:3} {d:17} {p[:34]:34}', ' '.join(f'{k} {x[0]:8.1e}' for k, x in zip(LIM, r)), ' | '.join(txt)[:200] if state == 'OUT' else '' if state == 'match' else state, f'(transient compared in {len(runs) - len(sk)} of {len(runs)} runs)' if sk else '')
    print('device cases:', len(C), n, 'tolerances', LIM, 'runs', len(RUNS))
    for w_ in sorted({x[0] for x in notes}): q = [x for x in notes if x[0] == w_]; print(f'  explained: {w_}: cases {sorted({x[1] for x in q})}, {len(q)} results, largest {max(x[4] for x in q):.1e}')
    for i, r in skipped.items(): print(f'  transient not compared, ngspice changes by up to {max(e for _, e in r):.1e} when its step is halved: {i} {C[i][0]} {C[i][1]} in {len(r)} runs')
    json.dump({f'{i} {C[i][0]} {C[i][1]} {k}': v[:2] for (i, k), v in tab.items()}, open(f'{w}/compare.json', 'w'), indent=0)
    fail = n['OUT'] or lost or sum(n.values()) != len(C); print('FAIL  device models' if fail else 'PASS  device models'); sys.exit(bool(fail))
if __name__ == '__main__': gen(*sys.argv[2:]) if sys.argv[1] == 'gen' else cmp(*sys.argv[2:])
