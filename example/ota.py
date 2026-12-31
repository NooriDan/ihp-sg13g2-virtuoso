"""make ota: the amplifier of config/ota.toml from the drawing to the simulation after layout.
1. DRC with Calibre and with KLayout: no marks          2. LVS with Calibre and with KLayout: a match, and no match when one width is changed
3. extraction with Quantus: resistance only, capacitance only, both; the totals per net against Magic with IHP's own extraction rules
4. simulation: schematic, layout without parasitics, with R, with C, with both
python3 example/ota.py [check pex sim]"""
import cmath, math, os, re, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
P_ = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [P_ + '/calibre', P_ + '/gen', P_ + '/sim']
from calibre import C, UP, calibre, convert, klayout, read_calibre, read_klayout
from conf import LIB, cadence, load, site
from compare import raw
import pex
O = load('ota'); T = site('WORK') + '/run/ota'; TOP = O['cell']['name']; GDS = T + '/ota.gds'; CDL = open(T + '/ota.cdl').read(); bad = []
def verdict(ok, text): print(f'  {"ok  " if ok else "FAIL"} {text}', flush=True); bad.extend([] if ok else [text])
def drc():
    d = T + '/drc'; os.makedirs(d); convert('drc', d + '/rules.svrf')
    open(d + '/run.svrf', 'w').write(f'LAYOUT PATH "{GDS}"\nLAYOUT PRIMARY "{TOP}"\nLAYOUT SYSTEM GDSII\nPRECISION 1000\nDRC RESULTS DATABASE "db" ASCII\nDRC SUMMARY REPORT "sum"\nDRC MAXIMUM RESULTS ALL\nINCLUDE "{d}/rules.svrf"\n')
    calibre(T, {'drc': 'calibre -drc -hier run.svrf'}); a = {k: v for k, v in read_calibre(d + '/db').items() if v}; return a
def drc_reference():
    klayout(f'{UP}/{C["drc"]["deck"]}', input=GDS, topcell=TOP, report=T + '/drc.lyrdb', log=T + '/drc_klayout.log', threads=1, **C['drc']['switches']); return read_klayout(T + '/drc.lyrdb')
def lvs_reference(name, cdl, deck=f'{UP}/{C["lvs"]["deck"]}', ports='true'):
    f = f'{T}/{name}.cdl'; open(f, 'w').write(cdl)
    t = klayout(deck, input=GDS, topcell=TOP, schematic=f, report=f'{T}/{name}.lvsdb', target_netlist=f'{T}/{name}.ext', run_mode='deep', thr=1, ignore_top_ports_mismatch=ports); return 'Congratulations! Netlists match' in t
MENU = f'{site("WORK")}/run/build/{LIB}/klayout/tech/lvs/sg13g2.lvs'                       # the copy in the library, which the menu runs with the pin names
pin = O['cell']['pins'][0][0]; renamed = re.sub(rf'\b{pin}\b', 'not_there', CDL)
first = O['rows'][0]['devices'][0][2]; wrong = CDL.replace(f'w={first}', f'w={float(first[:-1]) * 1.1:g}u', 1)
def checks(ex):
    shutil.rmtree(T + '/drc', ignore_errors=True)
    j = [ex.submit(f, *a) for f, *a in ((drc,), (drc_reference,), (pex.lvs, T + '/lvs', GDS, TOP, CDL), (pex.lvs, T + '/lvs_wrong', GDS, TOP, wrong), (lvs_reference, 'klayout_good', CDL), (lvs_reference, 'klayout_wrong', wrong), (lvs_reference, 'menu_good', CDL, MENU, 'false'), (lvs_reference, 'menu_pin', renamed, MENU, 'false'))]
    a, b, good, not_good, kg, kw, mg, mp = [x.result() for x in j]
    show = lambda r: ', '.join(f'{k} {len(v)}x at {v[0]}' for k, v in r.items()) or 'no marks'
    verdict(not a, 'DRC, Calibre: ' + show(a)); verdict(not b, 'DRC, KLayout: ' + show(b)); verdict(good, 'LVS, Calibre: match'); verdict(not not_good, 'LVS, Calibre: a changed width is found'); verdict(kg, 'LVS, KLayout: match'); verdict(not kw, 'LVS, KLayout: a changed width is found'); verdict(mg, 'LVS as the menu runs it, with pin names: match'); verdict(not mp, 'LVS as the menu runs it: a pin with another name in the layout is found')
def lines(text): return re.sub(r'\n\+', ' ', text).split('\n')
def dut(text, layout):
    """the amplifier as a Spectre subcircuit from CDL or an extracted netlist. layout: the transistor model leaves out the wiring near the gate (IHP's switch pre_layout), and
    source and drain areas come from the layout. Returns the text and the number of transistors, resistors, capacitors"""
    node = lambda n: '0' if n == '0' else re.sub(r'\W', '_', n); out = []; count = dict(M=0, R=0, C=0); on = False; pins = []
    for l in lines(text):
        w = l.split()
        if not w or w[0][0] == '*': continue
        if w[0].upper() == '.SUBCKT': on = w[1].upper() == TOP.upper(); pins = [node(x) for x in w[2:]] if on else pins; continue
        if w[0].upper() == '.ENDS': on = False; continue
        k = w[0][0].upper()
        if not on or k not in count: continue
        count[k] += 1; name = f'{k}{count[k]}'
        if k == 'M':
            q = dict(x.lower().split('=') for x in w[6:] if '=' in x and x[0] != '$'); keep = {a: q[a] for a in ('w', 'l', 'ng', 'm', *(('as', 'ad', 'ps', 'pd') if layout else ())) if a in q}
            out.append(f'{name} ({" ".join(map(node, w[1:5]))}) {w[5]} ' + ' '.join(f'{a}={v}' for a, v in keep.items()) + (' pre_layout=0' if layout else ''))
        else: out.append(f'{name} ({node(w[1])} {node(w[2])}) ' + ('resistor r=' if k == 'R' else 'capacitor c=') + w[3])
    return f'subckt {TOP} ({" ".join(pins)})\n' + '\n'.join(out) + f'\nends {TOP}\n', pins, count
def netnames(text, ref):
    """{net of a netlist: net of the reference}, found through the transistors: both start from the pin names, a net is known by the models, gates and other ends it meets"""
    def fets(t): return [(m[1].lower(), w[1:4]) for w in (l.split() for l in lines(t)) if w and w[0][0] in 'MXmx' for m in [re.search(r'\b(sg13_[lh]v_[np]mos)\b', ' '.join(w))] if m]
    def colour(t, pins):
        f = fets(t); c = {n: n if n in pins else '?' for _, w in f for n in w}
        for _ in range(4): c = {n: v if n in pins else str(sorted({(m, 'g', *sorted((c[d], c[s]))) if n == g else (m, c[g], c[s if n == d else d]) for m, (d, g, s) in f if n in (d, g, s)})) for n, v in c.items()}
        return c
    pins = {p for p, _ in O['cell']['pins']}; b = {v: k for k, v in colour(ref, pins).items()}; return {k.split('#')[0]: b.get(v, k) for k, v in colour(text, pins).items()}
X = O['extraction']
def pairs(cs, names):
    """aF between each two nets"""
    r = {}
    for (a, b), v in cs.items():
        k = frozenset((names.get(a, a), names.get(b, b)))
        if len(k) == 2: r[k] = r.get(k, 0) + v
    return r
def extraction(tech=None):
    """{type: netlist}; its capacitances are compared with Magic, which reads the same drawing with IHP's own extraction rules"""
    if not os.path.isdir(T + '/lvs/query_output'): pex.lvs(T + '/lvs', GDS, TOP, CDL)
    with ThreadPoolExecutor(2) as ex: q, m = ex.submit(pex.extract, T + '/lvs', TOP, X['types'], X['corner'], 'schematic', O['cell']['ground'], tech), ex.submit(pex.magic, T + '/magic', GDS, TOP); nets, mag = q.result(), m.result()
    for k in X['types']:
        if k not in nets: verdict(False, f'no netlist of the type {k}, see {T}/lvs'); continue
        n = dut(open(nets[k]).read(), True)[2]; ok = n['M'] == sum(int(d[4]) for r in O['rows'] for d in r['devices']) and (n['R'] > 0) == k.startswith('r') and (n['C'] > 0) == ('c' in k)
        verdict(ok, f'extraction {k}: {n["M"]} transistors, {n["R"]} resistors, {n["C"]} capacitors')
    if X['wires'] in nets:
        names = netnames(open(T + '/magic/out.spice').read(), CDL); a = pairs(pex.caps(open(nets[X['wires']]).read()), {}); b = pairs(mag, names)
        gate = {frozenset((w[2], x)) for w in (l.split() for l in lines(CDL)) if w and w[0][0] == 'M' for x in (w[1], w[3])}; wire = [k for k in {*a, *b} if k not in gate]
        print(f'  aF between nets     {X["wires"]:>8s}     Magic'); [print(f'     {"-".join(sorted(k)):14s}{a.get(k, 0):10.0f}{b.get(k, 0):10.0f}{"" if k in wire else "   with a gate edge"}') for k in sorted({*a, *b}, key=lambda k: sorted(k))]
        x, y = (sum(q.get(k, 0) for k in wire) for q in (a, b)); verdict(abs(x / y - 1) < X['magic'], f'capacitance of the wires: {x:.0f} aF, Magic {y:.0f} aF, {100 * (x / y - 1):+.1f} %')
    return nets
B = O['bench']; MODELS = load('models')['ade']['library']
def bench(name, text, layout, corner, temp):
    """one Spectre netlist: gain and bandwidth in open loop (a huge coil closes the loop for DC only), offset and a step in unity gain"""
    sub, pins, n = dut(text, layout); v = {**{p: p for p in pins}, O['cell']['supply']: 'vdd', O['cell']['ground']: '0'}
    inst = lambda i, **m: f'{i} ({" ".join({**v, **m}[p] for p in pins)}) {TOP}\n'; lo, hi = B['vcm'] - B['step'] / 2, B['vcm'] + B['step'] / 2
    return (f'// {name}\nsimulator lang=spectre\ninclude "{site("WORK")}/run/build/{LIB}/models/{MODELS}.scs" section={corner}\n{sub}'
        f'vdd (vdd 0) vsource dc={B["vdd"]}\nvin (a 0) vsource dc={B["vcm"]} mag=1\nvst (s 0) vsource type=pulse dc={lo} val0={lo} val1={hi} delay=5n rise=100p width=1\n'
        + inst('x1', inp='a', inn='fb', out='o1', ibias='b1') + f'i1 (vdd b1) isource dc={B["ibias"]}\nl1 (o1 fb) inductor l=1G\nc1 (fb 0) capacitor c=1\ncl1 (o1 0) capacitor c={B["cload"]}\n'
        + inst('x2', inp='s', inn='o2', out='o2', ibias='b2') + f'i2 (vdd b2) isource dc={B["ibias"]}\ncl2 (o2 0) capacitor c={B["cload"]}\n'
        f'o options temp={temp} tnom=27 reltol=1e-5 gmin=1e-12 rawfmt=nutascii save=selected\nsave o1 o2 vdd:p\ndc0 dc\nac0 ac start=1k stop=10G dec=20\ntr tran stop={B["stop"]} maxstep=50p\n')
def bench_ngspice(corner, temp):
    M = f'{UP}/{load("kit")["source"]["models"]}'; lo, hi = B['vcm'] - B['step'] / 2, B['vcm'] + B['step'] / 2; sub, pins, _ = dut(CDL, False); body = []
    for l in sub.split('\n')[1:-2]: m = re.match(r'(\w+) \((.*?)\) (.*)', l); body.append(f'x{m[1]} {m[2]} {m[3]}')
    v = {**{p: p for p in pins}, O['cell']['supply']: 'vdd', O['cell']['ground']: '0'}; inst = lambda i, **m: f'{i} {" ".join({**v, **m}[p] for p in pins)} {TOP}\n'
    return (f'* pre-layout\n.lib {M}/{B["corner_file"]} mos_{corner}\n.subckt {TOP} {" ".join(pins)}\n' + '\n'.join(body) + f'\n.ends\nvdd vdd 0 {B["vdd"]}\nvin a 0 dc {B["vcm"]} ac 1\nvst s 0 dc {lo} pulse({lo} {hi} 5n 100p 100p 1)\n'
        + inst('x1', inp='a', inn='fb', out='o1', ibias='b1') + f'i1 vdd b1 {B["ibias"]}\nl1 o1 fb 1e9\nc1 fb 0 1\ncl1 o1 0 {B["cload"]}\n' + inst('x2', inp='s', inn='o2', out='o2', ibias='b2')
        + f'i2 vdd b2 {B["ibias"]}\ncl2 o2 0 {B["cload"]}\n.options temp={temp} reltol=1e-5 gmin=1e-12\n.control\nset filetype=ascii\nset appendwrite\nsave v(o1) v(o2) i(vdd)\nop\nwrite pre.raw\nac dec 20 1k 10g\nwrite pre.raw\ntran 50p {B["stop"]} 0 50p\nwrite pre.raw\n.endc\n.end\n')
def results(f):
    """{quantity: value} of a result file with OP, AC and transient"""
    q = [{re.sub(r'^[vi]\((.*)\)$', r'\1', k.lower()).replace(':p', '').replace('#branch', ''): v for k, v in d.items()} for _, d in raw(f)]; op, ac, tr = q[0], q[1], q[2]
    x = lambda d: d[next(iter(d))]; fr = [abs(z) for z in x(ac)]; h = ac['o1']; g = [abs(z) for z in h]; k = next(i for i, z in enumerate(g) if z < 1)
    t = math.log(g[k - 1]) / math.log(g[k - 1] / g[k]); fu = fr[k - 1] * (fr[k] / fr[k - 1]) ** t; ph = [math.degrees(cmath.phase(z / h[0])) for z in h]; pm = 180 + ph[k - 1] + t * (ph[k] - ph[k - 1])
    ts, o = [z.real for z in x(tr)], tr['o2']; dev = [abs(z - o[-1]) / B['step'] - 0.01 for z in o]; i = max(i for i, z in enumerate(dev) if z > 0); settled = ts[i] + (ts[i + 1] - ts[i]) * dev[i] / (dev[i] - dev[i + 1])
    return {'supply current, uA': abs(op['vdd'][0]) * 1e6, 'output in unity gain, mV': op['o2'][0] * 1e3, 'gain, dB': 20 * math.log10(g[0]), 'unity-gain frequency, MHz': fu / 1e6, 'phase margin, deg': pm, 'settling to 1 %, ns': (settled - 5e-9) * 1e9}
def simulate(netlists):
    """before and after layout, side by side, at the corners of the table"""
    d = T + '/sim'; shutil.rmtree(d, ignore_errors=True); os.makedirs(d + '/ng'); jobs = []
    for c, temp in B['corners']:
        for k, (text, layout) in {'schematic': (CDL, False), **{k: (open(f).read(), True) for k, f in netlists.items()}}.items(): open(f'{d}/{k}_{c}.scs', 'w').write(bench(k, text, layout, c, temp)); jobs.append(f'{k}_{c}')
        os.makedirs(f'{d}/ng/{c}'); shutil.copy(site('WORK') + '/run/sim/ng/.spiceinit', f'{d}/ng/{c}/.spiceinit'); open(f'{d}/ng/{c}/pre.cir', 'w').write(bench_ngspice(c, temp))
    ng = [subprocess.Popen([site('NGSPICE', 'ngspice'), '-b', 'pre.cir'], cwd=f'{d}/ng/{c}', env={**os.environ, 'HOME': f'{d}/ng/{c}'}, stdout=open(f'{d}/ng/{c}/log', 'w'), stderr=subprocess.STDOUT) for c, _ in B['corners']]
    cadence(f"cd {d}\necho {' '.join(jobs)} | tr ' ' '\\n' | xargs -P {site('SPECTRE_JOBS', 3)} '-I@' spectre -64 +mt=2 -ahdlshipdbdir={site('WORK')}/run/sim/va @.scs -raw @.raw -format nutascii =log @.log >& /dev/null", d + '/go.csh')
    [p.wait() for p in ng]
    for c, temp in B['corners']:
        R = {}
        for k in ['schematic', *netlists]:
            try: R[k] = results(f'{d}/{k}_{c}.raw')
            except (OSError, IndexError, KeyError, StopIteration) as e: verdict(False, f'no result of {k} at {c}: {e!r}')
        try: ref = results(f'{d}/ng/{c}/pre.raw')
        except (OSError, IndexError, KeyError, StopIteration) as e: verdict(False, f'no ngspice result at {c}: {e!r}'); continue
        if 'schematic' not in R: continue
        print(f'  == {c}, {temp} degC' + ''.join(f'{k:>12s}' for k in ['ngspice', *R]))
        for q in ref: print(f'     {q:26s}' + ''.join(f'{r[q]:12.4f}' for r in [ref, *R.values()]))
        worst = max((abs(R['schematic'][q] / ref[q] - 1), q) for q in ref); verdict(worst[0] < B['tolerance'], f'schematic, Spectre against ngspice: largest difference {100 * worst[0]:.3f} % ({worst[1]})')
if __name__ == '__main__':
    todo = sys.argv[1:] or ['check', 'pex', 'sim']; nets = {}
    with ThreadPoolExecutor(8) as ex:
        if 'check' in todo: checks(ex)
    if 'layout' in todo or 'sim' in todo: nets['layout'] = T + '/lvs/lay.spi'                # the transistors as LVS extracts them, no wires
    if 'pex' in todo: nets.update(extraction())
    elif 'sim' in todo: nets.update({k: f for k in X['types'] for f in [f'{T}/lvs/{X["corner"]}_{k}.spi'] if os.path.exists(f)})
    if 'sim' in todo: simulate(nets)
    print('FAIL  OTA' if bad else 'PASS  OTA'); sys.exit(bool(bad))
