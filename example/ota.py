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
def lines(text): return re.sub(r'\n\+', ' ', text).split('\n')
DECKS = [d for d in C['drc']['decks'] if d['name'] in O['checks']['drc']]
def drc(deck):
    d = f'{T}/drc/{deck["name"]}'; os.makedirs(d); convert(deck, d + '/rules.svrf')
    open(d + '/run.svrf', 'w').write(f'LAYOUT PATH "{GDS}"\nLAYOUT PRIMARY "{TOP}"\nLAYOUT SYSTEM GDSII\nPRECISION 1000\nDRC RESULTS DATABASE "db" ASCII\nDRC SUMMARY REPORT "sum"\nDRC MAXIMUM RESULTS ALL\nINCLUDE "{d}/rules.svrf"\n')
    calibre(T + '/drc', {deck['name']: 'calibre -drc -hier run.svrf'}); return {k: v for k, v in read_calibre(d + '/db').items() if v}
def drc_reference(deck):
    f = f'{T}/drc_{deck["name"]}'; klayout(f'{UP}/{deck["deck"]}', before=[P_ + '/calibre/nets.rb'], input=GDS, topcell=TOP, report=f + '.lyrdb', log=f + '.log', threads=1, **{**deck['switches'], **deck.get('reference', {})}); return read_klayout(f + '.lyrdb')
def lvs_reference(name, cdl, deck=f'{UP}/{C["lvs"]["deck"]}', ports='true'):
    f = f'{T}/{name}.cdl'; open(f, 'w').write(cdl)
    t = klayout(deck, input=GDS, topcell=TOP, schematic=f, report=f'{T}/{name}.lvsdb', target_netlist=f'{T}/{name}.ext', run_mode='deep', thr=1, ignore_top_ports_mismatch=ports); return 'Congratulations! Netlists match' in t
MENU = f'{site("WORK")}/run/build/{LIB}/klayout/tech/lvs/sg13g2.lvs'                       # the copy in the library, which the menu runs with the pin names
pin = O['cell']['pins'][0][0]; renamed = re.sub(rf'\b{pin}\b', 'not_there', CDL)
first = next(iter(O['devices'].values()))['w']; wrong = CDL.replace(f'w={first}', f'w={float(first[:-1]) * 1.1:g}u', 1)
lost = '\n'.join(l for l in lines(CDL) if l.split()[:1] != ['M' + O['checks']['missing']])
def checks(ex):
    """every check at the same time; (what, whether it has to match, the run)"""
    shutil.rmtree(T + '/drc', ignore_errors=True)
    marks = [(f'DRC, {tool}, {d["name"]}', ex.submit(f, d)) for d in DECKS for tool, f in (('Calibre', drc), ('KLayout', drc_reference))]
    size, gone = 'a changed width is found', f'a missing {O["checks"]["missing"]} is found'
    runs = [('LVS, Calibre: match', True, ex.submit(pex.lvs, T + '/lvs', GDS, TOP, CDL)), ('LVS, KLayout: match', True, ex.submit(lvs_reference, 'klayout_good', CDL))]
    for what, name, cdl in ((size, 'wrong', wrong), (gone, 'lost', lost)):
        runs += [(f'LVS, Calibre: {what}', False, ex.submit(pex.lvs, f'{T}/lvs_{name}', GDS, TOP, cdl, False)), (f'LVS, KLayout: {what}', False, ex.submit(lvs_reference, 'klayout_' + name, cdl))]
    runs += [('LVS as the menu runs it, with pin names: match', True, ex.submit(lvs_reference, 'menu_good', CDL, MENU, 'false')), ('LVS as the menu runs it: a pin with another name in the layout is found', False, ex.submit(lvs_reference, 'menu_pin', renamed, MENU, 'false'))]
    for what, r in marks: r = r.result(); verdict(not r, f'{what}: ' + (', '.join(f'{k} {len(v)}x at {v[0]}' for k, v in r.items()) or 'no marks'))
    for what, match, r in runs: verdict(r.result() == match, what)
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
    if not os.path.isdir(f'{T}/lvs/{pex.S["folder"]}'): pex.lvs(T + '/lvs', GDS, TOP, CDL)
    with ThreadPoolExecutor(2) as ex: q, m = ex.submit(pex.extract, T + '/lvs', TOP, X['types'], X['corner'], 'schematic', O['cell']['ground'], tech), ex.submit(pex.magic, T + '/magic', GDS, TOP); nets, mag = q.result(), m.result()
    for k in X['types']:
        if k not in nets: verdict(False, f'no netlist of the type {k}, see {T}/lvs'); continue
        n = dut(open(nets[k]).read(), True)[2]; ok = n['M'] == sum(int(d['ng']) for d in O['devices'].values()) and (n['R'] > 0) == k.startswith('r') and (n['C'] > 0) == ('c' in k)
        verdict(ok, f'extraction {k}: {n["M"]} transistors, {n["R"]} resistors, {n["C"]} capacitors')
    if X['wires'] in nets:
        names = netnames(open(T + '/magic/out.spice').read(), CDL); a = pairs(pex.caps(open(nets[X['wires']]).read()), {}); b = pairs(mag, names)
        gate = {frozenset((w[2], x)) for w in (l.split() for l in lines(CDL)) if w and w[0][0] == 'M' for x in (w[1], w[3])}; wire = [k for k in {*a, *b} if k not in gate]
        print(f'  aF between nets     {X["wires"]:>8s}     Magic'); [print(f'     {"-".join(sorted(k)):14s}{a.get(k, 0):10.0f}{b.get(k, 0):10.0f}{"" if k in wire else "   with a gate edge"}') for k in sorted({*a, *b}, key=lambda k: sorted(k))]
        x, y = (sum(q.get(k, 0) for k in wire) for q in (a, b)); verdict(abs(x / y - 1) < X['magic'], f'capacitance of the wires: {x:.0f} aF, Magic {y:.0f} aF, {100 * (x / y - 1):+.1f} %')
    return nets
B = O['bench']; MODELS = load('models')['ade']['library']
def bench(name, text, layout, corner, temp):
    """one Spectre netlist: gain and bandwidth in open loop (a huge coil closes the loop for DC only), offset and a step in unity gain, and the gain round the loop there. For the last, a voltage in the loop
    of x3 and a current into the loop of x4: with both, the loop gain is right also where the signal passes backwards (Tian and others, 2001)"""
    sub, pins, n = dut(text, layout); v = {**{p: p for p in pins}, O['cell']['supply']: 'vdd', O['cell']['ground']: '0'}
    inst = lambda i, **m: f'{i} ({" ".join({**v, **m}[p] for p in pins)}) {TOP}\n'; lo, hi = B['vcm'] - B['step'] / 2, B['vcm'] + B['step'] / 2
    return (f'// {name}\nsimulator lang=spectre\ninclude "{site("WORK")}/run/build/{LIB}/models/{MODELS}.scs" section={corner}\n{sub}'
        f'vdd (vdd 0) vsource dc={B["vdd"]}\nvin (a 0) vsource dc={B["vcm"]} mag=1\nvst (s 0) vsource type=pulse dc={lo} val0={lo} val1={hi} delay=5n rise=100p width=1\n'
        + inst('x1', inp='a', inn='fb', out='o1', ibias='b1') + f'i1 (vdd b1) isource dc={B["ibias"]}\nl1 (o1 fb) inductor l=1G\nc1 (fb 0) capacitor c=1\ncl1 (o1 0) capacitor c={B["cload"]}\n'
        + inst('x2', inp='s', inn='o2', out='o2', ibias='b2') + f'i2 (vdd b2) isource dc={B["ibias"]}\ncl2 (o2 0) capacitor c={B["cload"]}\n'
        + f'vc (c 0) vsource dc={B["vcm"]}\nvd3 (vd3 0) vsource dc={B["vdd"]}\n' + ''.join(inst(f'x{k}', inp='c', inn=f'f{k}', out=f'o{k}', ibias=f'b{k}', **{O['cell']['supply']: 'vd3'}) + f'i{k} (vd3 b{k}) isource dc={B["ibias"]}\ncl{k} (o{k} 0) capacitor c={B["cload"]}\n' for k in (3, 4))
        + 'vt (f3 o3) vsource dc=0 mag=1\nva (n4 o4) vsource dc=0\nvb (n4 f4) vsource dc=0\nit (0 n4) isource dc=0 mag=1\n'
        f'o options temp={temp} tnom=27 reltol=1e-5 gmin=1e-12 rawfmt=nutascii save=selected\nsave o1 o2 f3 o4 vdd:p vd3:p vt:p vb:p\ndc0 dc\nac0 ac start=1k stop=10G dec=20\ntr tran stop={B["stop"]} maxstep=50p\nno (o1 0) noise start=1k stop=10G dec=20 iprobe=vin\n')
def bench_ngspice(corner, temp):
    M = f'{UP}/{load("kit")["source"]["models"]}'; lo, hi = B['vcm'] - B['step'] / 2, B['vcm'] + B['step'] / 2; sub, pins, _ = dut(CDL, False); body = []
    for l in sub.split('\n')[1:-2]: m = re.match(r'(\w+) \((.*?)\) (.*)', l); body.append(f'x{m[1]} {m[2]} {m[3]}')
    v = {**{p: p for p in pins}, O['cell']['supply']: 'vdd', O['cell']['ground']: '0'}; inst = lambda i, **m: f'{i} {" ".join({**v, **m}[p] for p in pins)} {TOP}\n'
    return (f'* pre-layout\n.lib {M}/{B["corner_file"]} mos_{corner}\n.subckt {TOP} {" ".join(pins)}\n' + '\n'.join(body) + f'\n.ends\nvdd vdd 0 {B["vdd"]}\nvin a 0 dc {B["vcm"]} ac 1\nvst s 0 dc {lo} pulse({lo} {hi} 5n 100p 100p 1)\n'
        + inst('x1', inp='a', inn='fb', out='o1', ibias='b1') + f'i1 vdd b1 {B["ibias"]}\nl1 o1 fb 1e9\nc1 fb 0 1\ncl1 o1 0 {B["cload"]}\n' + inst('x2', inp='s', inn='o2', out='o2', ibias='b2')
        + f'i2 vdd b2 {B["ibias"]}\ncl2 o2 0 {B["cload"]}\nvc c 0 {B["vcm"]}\nvd3 vd3 0 {B["vdd"]}\n' + ''.join(inst(f'x{k}', inp='c', inn=f'f{k}', out=f'o{k}', ibias=f'b{k}', **{O['cell']['supply']: 'vd3'}) + f'i{k} vd3 b{k} {B["ibias"]}\ncl{k} o{k} 0 {B["cload"]}\n' for k in (3, 4))
        + f'vt f3 o3 dc 0 ac 1\nva n4 o4 0\nvb n4 f4 0\nit 0 n4 dc 0 ac 1\n.options temp={temp} reltol=1e-5 gmin=1e-12\n.control\nset filetype=ascii\nset appendwrite\nsave v(o1) v(o2) v(f3) v(o4) i(vdd) i(vd3) i(vt) i(vb) inoise_spectrum\nop\nwrite pre.raw\nac dec 20 1k 10g\nwrite pre.raw\ntran 50p {B["stop"]} 0 50p\nwrite pre.raw\nnoise v(o1) vin dec 20 1k 10g\nsetplot noise1\nwrite pre.raw\n.endc\n.end\n')
def crossing(freq, wave):
    """frequency at which the magnitude falls to 1, and 180 degrees plus the phase there, counted from the phase at the start"""
    g = [abs(z) for z in wave]; k = next(i for i, z in enumerate(g) if z < 1); ph = [math.degrees(cmath.phase(z / wave[0])) for z in wave]
    t = math.log(g[k - 1]) / math.log(g[k - 1] / g[k]); return freq[k - 1] * (freq[k] / freq[k - 1]) ** t, 180 + ph[k - 1] + t * (ph[k] - ph[k - 1])
def results(f):
    """{quantity: value} of a result file with OP, AC, transient and noise"""
    q = [{re.sub(r'^[vi]\((.*)\)$', r'\1', k.lower()).replace(':p', '').replace('#branch', ''): v for k, v in d.items()} for _, d in raw(f)]; op, ac, tr, noise = q[:4]
    x = lambda d: [abs(z) for z in d[next(iter(d))]]; fu, pm = crossing(x(ac), ac['o1'])
    # the loop cut in two: a, c = the parts of the injected current and voltage that enter the input, v and i = the voltage and the current of the two sources
    loop = [1 / (a + c - 2 * a * c - 2 * i * v) - 1 for a, c, i, v in zip(ac['vb'], ac['f3'], ac['vt'], ac['o4'])]; lu, lp = crossing(x(ac), loop)
    ts, o = x(tr), tr['o2']; size = o[-1] - o[0]; dev = [abs(z - o[-1]) / size - 0.01 for z in o]; i = max(i for i, z in enumerate(dev) if z > 0); settled = ts[i] + (ts[i + 1] - ts[i]) * dev[i] / (dev[i] - dev[i + 1])
    vn = noise['in'] if 'in' in noise else noise['inoise_spectrum']; at = min(range(len(vn)), key=lambda i: abs(x(noise)[i] - 10e6))
    return {'supply current, uA': abs(op['vd3'][0]) / 2 * 1e6, 'static error, mV': (o[-1] - B['vcm'] - B['step'] / 2) * 1e3, 'gain, dB': 20 * math.log10(abs(ac['o1'][0])), 'unity-gain frequency, MHz': fu / 1e6, 'phase margin, deg': pm,
         'input noise at 10 MHz, nV/sqrt(Hz)': abs(vn[at]) * 1e9, 'settling to 1 %, ns': (settled - 5e-9) * 1e9, 'overshoot, %': 100 * (max(o) - o[-1]) / size, 'loop: unity-gain frequency, MHz': lu / 1e6, 'loop: phase margin, deg': lp}
def spice(s): m = re.fullmatch(r'([-+.\de]+?)([fpnumkMG]?)', s); return float(m[1]) * dict(f=1e-15, p=1e-12, n=1e-9, u=1e-6, m=1e-3, k=1e3, M=1e6, G=1e9).get(m[2], 1)
def maestro(corner, ref):
    """the values that the test benches gave in ADE Assembler, against ours"""
    if not os.path.exists(T + '/benches.txt'): return
    rows = {(w[0], w[1]): w[3] for w in (l.split('\t') for l in open(T + '/benches.txt').read().split('\n') if l) if w[2] == corner}
    for b in O['benches']:
        off = []; missed = []
        for name, _, spec, factor, quantity in b['outputs']:
            try: v = float(rows[b['name'], name]); d = abs(v * factor / ref[quantity] - 1); lim = [spice(s) for s in spec[1:]]; met = {'lt': v < lim[0], 'gt': v > lim[0], 'range': lim[0] <= v <= lim[-1]}[spec[0]]
            except (ValueError, KeyError): d = math.inf; met = False
            off.append((d, name)); missed += [] if met else [name]
        w = max(off); verdict(w[0] < B['maestro'] and not missed, f'{b["name"]} in ADE Assembler: largest difference {100 * w[0]:.2f} % ({w[1]}), specifications ' + ('met' if not missed else 'not met: ' + ' '.join(missed)))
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
        for q in R['schematic']: print(f'     {q:36s}' + ''.join(f'{r[q]:12.4f}' for r in [ref, *R.values()]))
        worst = max((abs(R['schematic'][q] / ref[q] - 1), q) for q in ref); verdict(worst[0] < B['tolerance'], f'schematic, Spectre against ngspice: largest difference {100 * worst[0]:.3f} % ({worst[1]})')
        maestro(c, R['schematic'])
if __name__ == '__main__':
    todo = sys.argv[1:] or ['check', 'pex', 'sim']; nets = {}
    with ThreadPoolExecutor(8) as ex:
        if 'check' in todo: checks(ex)
    if 'layout' in todo or 'sim' in todo: nets['layout'] = T + '/lvs/lay.spi'                # the transistors as LVS extracts them, no wires
    if 'pex' in todo: nets.update(extraction())
    elif 'sim' in todo: nets.update({k: f for k in X['types'] for f in [f'{T}/lvs/{X["corner"]}_{k}.spi'] if os.path.exists(f)})
    if 'sim' in todo: simulate(nets)
    print('FAIL  OTA' if bad else 'PASS  OTA'); sys.exit(bool(bad))
