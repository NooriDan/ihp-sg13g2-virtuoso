"""check.py [noise|process|mismatch|ring ...] (make stat): noise, Monte Carlo and a ring oscillator, ngspice against Spectre. Exit 1 when a limit is passed.
MODELS = <library>/models checks an installed library instead of the generated files. The circuits, conditions and limits are in config/checks.toml."""
import os, re, shutil, subprocess, sys, statistics as st
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import compare as c
from conf import cadence, load, site, source
K = load('checks'); FAM = K['family']; DEV = {d['name']: (i, d) for i, d in enumerate(K['device'])}; bad = []
up, work = map(os.path.abspath, (site('IHP'), site('WORK') + '/run/sim')); W = work + '/check'; os.makedirs(W, exist_ok=True); os.chdir(W)
M = source(up, 'models'); init = open(work + '/ng/.spiceinit').read(); INC = os.environ.get('MODELS', work + '/sp/models')
JOBS = int(site('NG_JOBS', 12))
def judge(ok, text): bad.extend([] if ok else [text]); return '' if ok else '  <-- FAIL'
def ng(name, text, seed=None, t=100):
    d = f'{W}/ng{name}'; os.makedirs(d, exist_ok=True); open(d + '/.spiceinit', 'w').write(init + (f'set rndseed={seed}\n' if seed else '')); open(d + '/a.cir', 'w').write(text)
    return subprocess.run([site('NGSPICE', 'ngspice'), '-b', 'a.cir'], cwd=d, capture_output=True, text=True, errors='replace', timeout=t, env={**os.environ, 'HOME': d, 'OMP_NUM_THREADS': '1'}).stdout
def spectre(decks):
    for n, t in decks.items():
        open(f'{W}/{n}.scs', 'w').write('simulator lang=spectre\n' + t)
        if os.path.exists(f'{n}.raw'): os.remove(f'{n}.raw')                 # an old result must not stand in for a failed run
    cadence(f'cd {W}\necho ' + ' '.join(decks) + f" | tr ' ' '\\n' | xargs -P {site('SPECTRE_JOBS', 3)} '-I@' spectre -64 +mt={site('SPECTRE_THREADS', 4)} -ahdlshipdbdir={work}/va @.scs -raw @.raw -format nutascii =log @.log > /dev/null", f"{W}/r_{'_'.join(decks)[:40]}.csh")
    r = {}
    for n in decks:
        if os.path.exists(f'{n}.raw'): r[n] = [(p, {c.key(k): v for k, v in d.items()}) for p, d in c.raw(f'{n}.raw')]
        else: r[n] = []; judge(False, f'Spectre: {n}'); print(n, 'failed:', subprocess.run(f'grep -A2 ERROR {n}.log | head -8', shell=True, capture_output=True, text=True).stdout)
    return r
def libs(kind): return ''.join(f'.lib {M}/{f["file"]}.lib {f[kind]}\n' for f in FAM)
def incs(end=''): return f'include "{INC}/sg13g2_va.scs"\n' + ''.join(f'include "{INC}/{f["file"]}.scs" section={f["typical"]}{end}\n' for f in FAM)
def body(lang, dev, extra=''):
    o = []
    for k, (i, d) in dev.items():
        w = [x + str(i) if x in ('n', 'g') else x for x in d['call'].split()]; q = next(j for j, x in enumerate(w) if not re.fullmatch(r'0|[ng]\d+', x))
        o.append(f'x{k} {" ".join(w)}{extra}' if lang == 'ng' else f'x{k} ({" ".join(w[:q])}) {" ".join(w[q:])}{extra}')
        for a, key in (('n', 'out'), ('g', 'in')):
            if key in d: o.append(f'v{a}{i} {a}{i} 0 dc {d[key]}' + (' ac 1' if a == 'n' else '') if lang == 'ng' else f'v{a}{i} ({a}{i} 0) vsource dc={d[key]}' + (' mag=1' if a == 'n' else ''))
    return '\n'.join(o) + '\n'
OPT = '.options temp=27 reltol=1e-6 gmin=1e-15 abstol=1e-15\n'; SOPT = 'o options temp=27 tnom=27 reltol=1e-6 gmin=1e-15 iabstol=1e-15 rawfmt=nutascii save=selected\n'
def noise():
    Q = K['noise']; np = Q['points']; n = '* noise\n' + libs('typical') + body('ng', DEV) + ''.join(f'h{k} o{k} 0 vn{i} 1\n' for k, (i, _) in DEV.items()) + OPT + '.control\nset filetype=ascii\nset appendwrite\n'
    for j, (k, (i, d)) in enumerate(DEV.items()):
        n += f'noise v(o{k}) vn{i} dec 1 {Q["start"]} {Q["stop"]}{" 1" if "noise_remove" in d else ""}\nsetplot noise{2 * j + 1}\nprint onoise_spectrum\n' + (f'print onoise_q.x{k}.{d["noise_remove"]}\n' if 'noise_remove' in d else '')
    rows = [float(x) for x in re.findall(r'^\d+\t\S+\s+(\S+)', ng('noise', n + '.endc\n.end\n'), re.M)]
    s = incs() + body('sp', DEV) + ''.join(f'h{k} (o{k} 0) ccvs probe=vn{i} rm=1\n' for k, (i, _) in DEV.items()) + SOPT + ''.join(f'n{k} (o{k} 0) noise start={Q["start"]} stop={Q["stop"]} dec=1\n' for k in DEV)
    r = [d for _, d in spectre({'noise': s})['noise'] if any('out' in k for k in d)]; print(f'noise current at the output, A/sqrt(Hz), {Q["start"]} .. {Q["stop"]} Hz')
    want = np * (len(DEV) + sum('noise_remove' in d for _, d in DEV.values()))
    if len(rows) != want or len(r) != len(DEV): print(judge(False, f'noise: ngspice gave {len(rows)} of {want} values, Spectre {len(r)} of {len(DEV)} devices')); return
    for j, (k, (i, d)) in enumerate(DEV.items()):
        a = rows[:np]; del rows[:np]
        if 'noise_remove' in d: a = [(x * x - y * y) ** .5 for x, y in zip(a, rows)]; del rows[:np]
        b = [abs(x) for x in r[j]['out']]; e = max(abs(y / x - 1) for x, y in zip(a, b)); skip = d.get('noise_unverified')
        print(f'  {k:8} ngspice {a[0]:.3e} {a[np // 2]:.3e} {a[-1]:.3e}  Spectre {b[0]:.3e} {b[np // 2]:.3e} {b[-1]:.3e}  largest difference {e:.1e}' + (f'  not judged: {skip}' if skip else judge(e < d.get('noise_limit', Q['limit']), f'noise of {k}')))
def montecarlo(kinds):
    Q = K['montecarlo']; N = Q['runs']; f = 1e6 / 6.283185307179586; decks = {}; NG = {}; cap = Q['capacitor']
    for kind in kinds:
        x = '' if kind == 'process' else ' mm_ok=1'; B = {k: v for k, v in DEV.items() if v[1].get('montecarlo', True) and v[1].get(kind, True)}; shown = ' '.join(f'i(vn{i})' for i, _ in B.values())
        t = f'* mc\n{libs(kind)}' + body('ng', B, x) + f'xc a1 0 {cap}{x}\nvc a1 0 dc 0 ac 1\n' + OPT + f'.control\nop\nprint {shown}\nac lin 1 {f:.3f} {f:.3f}\nprint mag(i(vc))\n.endc\n.end\n'
        with ThreadPoolExecutor(JOBS) as ex: out = list(ex.map(lambda i: ng(f'{kind}_{i}', t, seed=i + 1), range(N)))
        NG[kind] = {k: [float(m[1]) for o in out if (m := re.search(rf'^i\(vn{i}\) = (\S+)', o, re.M))] for k, (i, _) in B.items()}; NG[kind]['cmim'] = [float(m[1]) for o in out if (m := re.search(r'^mag\(i\(vc\)\) = (\S+)', o, re.M))]
        for i in range(N): shutil.rmtree(f'{W}/ng{kind}_{i}')
        decks[kind] = incs('_mc') + body('sp', B, x) + f'xc (a1 0) {cap}{x}\nvc (a1 0) vsource dc=0 mag=1\n' + SOPT + 'save ' + ' '.join(f'vn{i}:p' for i, _ in B.values()) + ' vc:p\n' + \
            f'm montecarlo numruns={N} seed={Q["seed"]} variations={kind} savefamilyplots=yes donominal=no {{\nop1 dc oppoint=no\nac1 ac values=[{f:.3f}]\n}}\n'
    r = spectre(decks); print(f'Monte Carlo, {N} runs each: mean and sigma/mean in %, ngspice | Spectre (a sigma from {N} runs is itself good to {100 / (2 * N) ** .5:.1f} %, 1 sigma)')
    for kind in decks:
        P = [d for _, d in r[kind]]; SP = {}
        for k in NG[kind]:
            key = 'vc' if k == 'cmim' else f'vn{DEV[k][0]}'; b = [x for d in P if key in d and (isinstance(d[key][0], complex)) == (k == 'cmim') for x in map(abs, d[key][:1])]; a = list(map(abs, NG[kind][k]))
            if len(a) != N or len(b) != N: print(f'  {kind} {k}: {len(a)} runs of ngspice, {len(b)} of Spectre' + judge(False, f'{kind} of {k}: runs are missing')); continue
            SP[k] = b; sa, sb = st.stdev(a) / st.mean(a), st.stdev(b) / st.mean(b); z = (sb - sa) / max(1e-12, ((sa ** 2 + sb ** 2) / 2 / N) ** .5)
            print(f'  {kind:8} {k:7} {st.mean(a):.4e} {100 * sa:7.3f} | {st.mean(b):.4e} {100 * sb:7.3f}   sigma differs by {100 * (sb / sa - 1) if sa > 1e-9 else 0:+5.1f} % = {z:+.1f} standard errors' + judge(abs(z) < Q['sigma_limit'], f'{kind} spread of {k}'))
        ks = [k for k in SP if st.stdev(SP[k]) > 1e-9 * st.mean(SP[k])]; z = []
        for i, k in enumerate(ks):
            for o in ks[:i]: ra, rb = (st.correlation(list(map(abs, q[k])), list(map(abs, q[o]))) for q in (NG[kind], SP)); z.append(((rb - ra) / (((1 - ra ** 2) ** 2 + (1 - rb ** 2) ** 2) / N) ** .5, k, o, ra, rb))
        if not z: continue
        z.sort(key=lambda q: -abs(q[0])); far = judge(abs(z[0][0]) < Q['correlation_limit'], f'{kind} correlation of {z[0][1]} and {z[0][2]}')
        print(f'  {kind}: correlation between devices, {len(z)} pairs, largest differences in standard errors:', '; '.join(f'{b}-{o} {ra:+.3f} | {rb:+.3f} ({e:+.1f})' for e, b, o, ra, rb in z[:3]) + far)
def ring():
    Q = K['ring']; N = Q['stages']
    def net(lang, vdd):
        o = [f'vdd vdd 0 dc {vdd}' if lang == 'ng' else f'vdd (vdd 0) vsource dc={vdd}']
        for i in range(N):
            a, b = f's{i}', f's{(i + 1) % N}'
            for n, nodes, d in ((f'xn{i}', f'{b} {a} 0 0', Q['nmos']), (f'xp{i}', f'{b} {a} vdd vdd', Q['pmos'])): o.append(f'{n} {nodes} {d}' if lang == 'ng' else f'{n} ({nodes}) {d}')
            o.append(f'c{i} {b} 0 {Q["load"]}' if lang == 'ng' else f'c{i} ({b} 0) capacitor c={Q["load"]}')
        return '\n'.join(o) + '\n'
    def freq(t, v, vm):
        x = [t[i - 1] + (vm - v[i - 1]) / (v[i] - v[i - 1]) * (t[i] - t[i - 1]) for i in range(1, len(v)) if v[i - 1] < vm <= v[i]]; x = [y for y in x if y > Q['settle']]; return (len(x) - 1) / (x[-1] - x[0])
    def one(p):
        mc, T, v = p; n = f'ring{mc}{T}'; step, stop = Q['step'], Q['stop']
        ng(n, f'* ring\n.lib {M}/{Q["file"]}.lib mos_{mc}\n' + net('ng', v) + f'.options temp={T} reltol=1e-5 method=trap\n.ic v(s0)=0 v(s1)={v}\n.control\nset filetype=ascii\nsave v(s0) i(vdd)\ntran {step} {stop} 0 {step}\nwrite r.raw\n.endc\n.end\n')
        d = {k.lower(): x for k, x in c.raw(f'{W}/ng{n}/r.raw')[0][1].items()}; return freq(d['time'], d['v(s0)'], v / 2)
    decks = {f'ring_{mc}{T}': f'include "{INC}/sg13g2_va.scs"\ninclude "{INC}/{Q["file"]}.scs" section=mos_{mc}\n' + net('sp', v) + f'o options temp={T} reltol=1e-5 rawfmt=nutascii save=selected\nsave s0\nic s0=0 s1={v}\nt1 tran stop={Q["stop"]} maxstep={Q["step"]} method=traponly\n'
        f'p1 (s0 0) pss fund={Q["guess"]} harms=10 tstab=2n errpreset=conservative autotstab=yes\nn1 (s0 0) pnoise start=10k stop=100M dec=1 maxsideband=10 noisetype=timeaverage\n' for mc, T, v in Q['corners']}
    with ThreadPoolExecutor(JOBS) as ex: r = ex.submit(spectre, decks); fa = list(ex.map(one, Q['corners'])); r = r.result()
    print(f'ring of {N} inverters, GHz: ngspice transient | Spectre transient | Spectre PSS')
    for (mc, T, v), f in zip(Q['corners'], fa):
        n = f'ring_{mc}{T}'; q = r[n]
        if not q: continue
        t = next(d for p, d in q if 'time' in d and 'tran' in p.lower()); g = freq([z.real for z in t['time']], t['s0'], v / 2); m = re.findall(r'Fundamental frequency is ([\d.]+) (\w+)', open(n + '.log').read(), re.I)
        pf = float(m[-1][0]) * {'GHz': 1e9, 'MHz': 1e6}[m[-1][1]] if m else 0
        print(f'  {mc} {T:4} degC {v:.2f} V  {f / 1e9:.5f} | {g / 1e9:.5f} ({100 * (g / f - 1):+.3f} %) | {pf / 1e9:.5f} ({100 * (pf / g - 1):+.3f} % from the transient)' + judge(abs(g / f - 1) < Q['transient_limit'] and abs(pf / g - 1) < Q['pss_limit'], n))
if __name__ == '__main__':
    what = sys.argv[1:] or ['noise', 'process', 'mismatch', 'ring']
    if 'noise' in what: noise()
    if kinds := [k for k in ('process', 'mismatch') if k in what]: montecarlo(kinds)
    if 'ring' in what: ring()
    print('FAIL  ' + '; '.join(bad) if bad else 'PASS  ' + ', '.join(what)); sys.exit(bool(bad))
