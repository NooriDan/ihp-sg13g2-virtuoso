#!/usr/bin/env python3
"""compare.py [pvt|mc] (make example-check): the ring oscillator of the example in ngspice with IHP's own files, against what ADE Assembler
reported from the schematic: frequency and supply power at every PVT point, or their Monte Carlo spread. Numbers: config/example.toml."""
import csv, os, re, statistics as st, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../gen'))
from conf import load, site, source
X = load('example'); W = site('WORK') + '/run'; M = source(os.path.abspath(site('IHP')), 'models'); init = open(W + '/sim/ng/.spiceinit').read()
JOBS = int(site('NG_JOBS', 16)); N = X['check']['samples']; S_, K = X['ring'], X['check']; mc = sys.argv[1:] == ['mc']
V = X['variables']; n_ = S_['stages']; l_ = S_['length']; wp = float(V['wn'][:-1]) * S_['p_over_n']
def ring(sec, T, vdd, step, seed=None, mm=''):
    o = [f'* ring\n.lib {M}/{K["corner_file"]} {sec}', f'vdd vdd 0 dc {vdd}']
    for i in range(n_):
        a, b = f's{i}', f's{(i + 1) % n_}'
        o += [f'xn{i} {b} {a} 0 0 {S_["nmos"]} w={V["wn"]} l={l_}{mm}', f'xp{i} {b} {a} vdd vdd {S_["pmos"]} w={wp:g}{V["wn"][-1]} l={l_}{mm}', f'c{i} {b} 0 {V["cload"]}']
    ic = ' '.join(f'v(s{i + 1})={vdd if x == "vdd" else x}' for i, x in enumerate(S_['start']))
    o.append(f'.options temp={T} {K["options"]}\n.ic {ic}\n.control\nset filetype=ascii\nsave v(s0) i(vdd)\ntran {step} {K["stop"]} 0 {step}\n'
             f'meas tran t1 when v(s0)={vdd / 2} rise=1 td={K["from"]}\nmeas tran t2 when v(s0)={vdd / 2} rise={K["periods"] + 1} td={K["from"]}\nmeas tran iav avg i(vdd) from={K["from"]} to={K["stop"]}\n.endc\n.end\n')
    with tempfile.TemporaryDirectory() as d:
        open(d + '/.spiceinit', 'w').write(init + (f'set rndseed={seed}\n' if seed else '')); open(d + '/a.cir', 'w').write('\n'.join(o))
        t = subprocess.run([site('NGSPICE', 'ngspice'), '-b', 'a.cir'], cwd=d, capture_output=True, text=True, errors='replace', timeout=100, env={**os.environ, 'HOME': d}).stdout
    g = lambda k: float(re.search(rf'^{k}\s*=\s*(\S+)', t, re.M)[1]); return K['periods'] / (g('t2') - g('t1')), -vdd * g('iav')
FILE = load('models')['ade']['library'] + '.scs'; FIRST = load('models')['ade']['sections'][0]
rows = list(csv.reader(open(f'{W}/ex_pvt/pvt.csv'))); row = lambda name: next(r for r in rows if len(r) > 1 and r[1] == name)
c0 = row(FILE).index(FIRST)
bad = []; P = list(zip(row(FILE)[c0:], map(float, row('temperature')[c0:]), map(float, row('vdd')[c0:])))
with ThreadPoolExecutor(JOBS) as ex:
    if not mc: R = list(ex.map(lambda p: ring('mos_' + p[0], p[1], p[2], K['step_pvt']), P))
    for k, name in enumerate(() if mc else K['outputs']):
        a = list(map(float, row(name)[-len(P):])); e = [x / r[k] - 1 for x, r in zip(a, R)]; w = max(range(len(P)), key=lambda i: abs(e[i]))
        print(f'{name}: {len(P)} PVT points, ADE from the schematic against ngspice: largest difference {100 * e[w]:+.3f} % at {P[w]}, mean {100 * st.mean(map(abs, e)):.3f} %'); bad += [name] * (abs(e[w]) > K['pvt_limit'])
    if mc:
        S = {k: list(ex.map(lambda i: ring('mos_tt' + x, 27, float(V['vdd']), K['step_mc'], i + 1, m), range(N))) for k, x, m in (('process', '_stat', ''), ('mismatch', '_mismatch', ' mm_ok=1'))}
        for k, name in enumerate(K['outputs']):
            r = next(r for r in csv.reader(open(f'{W}/ex_mc/mc.csv')) if len(r) > 7 and r[1] == name); f = lambda s: float(s); n = int(re.search(r'/(\d+)', r[2])[1])
            s = {q: st.stdev(x[k] for x in S[q]) for q in S}; both = sum(v * v for v in s.values()) ** .5; mean = st.mean(x[k] for x in S['process'])
            z = (f(r[7]) - both) / both / (1 / 2 / n + 1 / 2 / N) ** .5
            print(f'{name}: Monte Carlo, ADE {n} samples: mean {f(r[6]):.4g} sigma {f(r[7]):.4g}; ngspice {N} process + {N} mismatch: mean {mean:.4g} sigma {both:.4g} (process {s["process"]:.4g}, mismatch {s["mismatch"]:.4g}); sigma differs by {z:+.1f} standard errors'); bad += [name] * (abs(z) > K['sigma_limit'])
print('FAIL  example: ' + ', '.join(bad) if bad else 'PASS  example against ngspice'); sys.exit(bool(bad))
