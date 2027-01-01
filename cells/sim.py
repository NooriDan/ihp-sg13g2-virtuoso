#!/usr/bin/env python3
"""make cells-sim: some cells in Spectre, from the netlist that Virtuoso writes: their logic step by step, and the delay of the inverter against IHP's Liberty file."""
import os, re, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, HERE + '/../gen', HERE + '/../sim']
import compare
from conf import LIB, cadence, load, site
from read import number
C = load('cells')['simulation']; W = site('WORK'); T = W + '/run/cells/check/sim'; MODEL = f'{W}/run/build/{LIB}/models/{load("models")["ade"]["library"]}.scs'
def subcircuits(file):
    """{name: (pins, text)} of a netlist for Spectre"""
    t = re.sub(r'\\\n\s*', ' ', open(file).read()); return {m[1]: (m[2].replace('\\', '').split(), m[0]) for m in re.finditer(r'(?ms)^subckt (\S+) (.*?)$.*?^ends \1$', t)}
def needed(name, sub):
    """the text of a subcircuit and of those it calls"""
    found, todo = {}, [name]
    while todo:
        n = todo.pop()
        if n not in found: found[n] = sub[n][1]; todo += [w for w in re.findall(r'\)\s+(\S+)', sub[n][1]) if w in sub]
    return found
def wave(values, high, step, edge):
    """a piecewise linear source: one level for each step, c = low, then high from the middle on; `edge` is the time of the whole ramp"""
    p = [(0, 0 if values[0] in '0cx' else high)]
    for i, v in enumerate(values):
        for t, x in ([(i * step, 0), ((i + 0.5) * step, high)] if v == 'c' else [(i * step, high * (v == '1'))]):
            if p[-1][1] != x: p += [(t, p[-1][1]), (t + edge, x)]
    return 'wave=[' + ' '.join(f'{t:.6g} {x:g}' for t, x in p) + ']'
def table(cell, kind):
    """(slews, loads, rows) of a table in the Liberty file"""
    t = open(f'{site("IHP")}/{C["delay"]["library"]}').read(); t = t[t.index(f'cell ({cell})'):]; t = t[t.index(f'{kind} ('):]; n = lambda s: [float(x) for x in re.findall(r'[\d.]+', s)]
    return n(re.search(r'index_1 \("(.*?)"', t)[1]), n(re.search(r'index_2 \("(.*?)"', t)[1]), [n(r) for r in re.findall(r'"(.*?)"', re.search(r'(?s)values \((.*?)\);', t)[1])]
def crossing(t, v, level, rising, after):
    for i in range(1, len(t)):
        if t[i] > after and (v[i - 1] < level <= v[i] if rising else v[i - 1] > level >= v[i]): return t[i - 1] + (t[i] - t[i - 1]) * (level - v[i - 1]) / (v[i] - v[i - 1])
    return float('nan')
def spectre(name, options=''):
    """runs <name>.scs in the folder of this check; the waveforms, names in small letters"""
    cadence(f'cd {T}\nspectre -64 {options} +mt={site("SPECTRE_THREADS", 4)} -ahdlshipdbdir={W}/run/sim/va {name}.scs -raw {name}.raw -format nutascii =log {name}.log > /dev/null', f'{T}/{name}.csh')
    if not os.path.exists(f'{T}/{name}.raw'): print(open(f'{T}/{name}.log').read()[-2000:]); print('FAIL  Spectre did not run'); sys.exit(1)
    return {k.lower(): v for k, v in compare.raw(f'{T}/{name}.raw')[0][1].items()}
def memory(sub):
    """words written into a whole memory and read back, from its schematic; the steps that went wrong"""
    m = C['memory']; pins = sub[m['cell']][0]; steps = [s.split() for s in m['steps']]; step, edge = number(m['period']), number(C['edge']); vdd = C['supplies']['VDD']; node = lambda p: re.sub(r'\W', '_', p); body = []; bad = []; out = {}
    for p in pins:
        name, bit = re.fullmatch(r'(\w+!?)(?:<(\d+)>)?', p).groups(); k = int(bit or 0)
        if name.startswith(('VDD', 'VSS')): body.append(f'V_{node(p)} ({node(p)} 0) vsource dc={vdd if name.startswith("VDD") else 0}'); continue
        if name.endswith('_DOUT'): out[k] = node(p); body.append(f'C_{node(p)} ({node(p)} 0) capacitor c=10f'); continue
        v = ['c' if name.endswith('_CLK') else '1' if name in m['high'] else str(int(s[0] == ('write' if name.endswith('_WEN') else 'read'))) if name.endswith(('_WEN', '_REN')) else str((int(s[1]) if name.endswith('_ADDR') else int(s[2], 16) if s[0] == 'write' else 0) >> k & 1) for s in steps]
        body.append(f'V_{node(p)} ({node(p)} 0) vsource type=pwl {wave(v, vdd, step, edge)}')
    open(T + '/memory.scs', 'w').write(f'simulator lang=spectre\nglobal 0 sub!\ninclude "{MODEL}" section=tt\n' + '\n'.join(needed(m['cell'], sub).values()) + f'\nX0 ({" ".join(map(node, pins))}) {m["cell"]}\nSsub (sub! 0) vsource dc=0\n' + '\n'.join(body) + f'\no options save=selected\nsave {" ".join(out.values())}\nt tran stop={len(steps) * step:g}\n')
    r = spectre('memory', m['options'])
    for i, s in enumerate(steps):
        if s[0] == 'read':
            v = [compare.interp((i + 0.98) * step, r['time'], r[out[k].lower()]) for k in sorted(out)]; got = sum((x > vdd / 2) << k for k, x in enumerate(v)); clear = all(x < C['near'] * vdd or x > (1 - C['near']) * vdd for x in v)
            if got != int(s[2], 16) or not clear: bad.append(f'{m["cell"]}: address {s[1]} gives {got:04X}, expected {s[2]}' + ('' if clear else ', some bits at no clear level'))
    print(f'{m["cell"]}: {len(steps)} steps, {"right" if not bad else "; ".join(bad)}'); return bad
def main():
    shutil.rmtree(T, ignore_errors=True); os.makedirs(T); sub = {}; step, edge = number(C['step']), number(C['edge']); bad = []
    for l in ('sg13g2_stdcell', 'sg13g2_io'): sub.update(subcircuits(f'{W}/run/cells/check/{l}/all/spectre/schematic/netlist/input.scs'))
    text, body, save, length = {}, [], [], 0
    for k, c in enumerate(C['case']):
        pins = sub[c['cell']][0]; text.update(needed(c['cell'], sub)); node = lambda p: f'c{k}_{p}'; supply = lambda p: f's_{p}'.replace('!', ''); level = lambda p: C['supplies'][c.get('levels', {}).get(p, 'VDD')]; steps = [s.split(' > ') for s in c['steps']]; length = max(length, len(steps))
        body.append(f'X{k} ({" ".join(supply(p) if p in C["supplies"] else node(p) for p in pins)}) {c["cell"]}')
        for i, p in enumerate(c['inputs']): body.append(f'V{k}_{i} ({node(p)} 0) vsource type=pwl {wave([s[0][i] for s in steps], level(p), step, edge)}')
        for i, p in enumerate(c['outputs']): body.append(f'C{k}_{i} ({node(p)} 0) capacitor c={c.get("load", {}).get(p, "10f")}'); body += [f'R{k}_{i} ({node(p)} s_hold{i}{k}) resistor r=10k', f'V{k}_h{i} (s_hold{i}{k} 0) vsource dc={0.4 * level(p)}'] if any(s[1][i] == 'x' for s in steps) else []
        save += map(node, c['inputs'] + c['outputs'])
    d = C['delay']; ramp = d['slew'] / 0.6                           # the file counts a slew from 20 to 80 %
    for k, pf in enumerate(d['loads']):
        p = sub[d['cell']][0]; text.update(needed(d['cell'], sub)); body += [f'D{k} ({" ".join({"VDD": "s_VDD", "VSS": "s_VSS", "A": "d_in", "Y": f"d_{k}"}[x] for x in p)}) {d["cell"]}', f'DC{k} (d_{k} 0) capacitor c={pf}p']; save.append(f'd_{k}')
    body.append(f'D_in (d_in 0) vsource type=pwl wave=[0 0 5n 0 {5 + ramp:.6g}n {d["vdd"]} 15n {d["vdd"]} {15 + ramp:.6g}n 0]'); save.append('d_in'); stop = length * step
    body += [f'S{i} (s_{n.replace("!", "")} 0) vsource dc={v}' for i, (n, v) in enumerate(C['supplies'].items()) if n != 'sub!'] + ['Ssub (sub! 0) vsource dc=0']
    open(T + '/cells.scs', 'w').write(f'simulator lang=spectre\nglobal 0 sub!\ninclude "{MODEL}" section=tt\n' + '\n'.join(text.values()) + '\n' + '\n'.join(body) + f'\no options temp={d["temperature"]} reltol=1e-4 save=selected\nsave {" ".join(save)}\nt tran stop={stop:g} maxstep=0.2n errpreset=conservative\n')
    r = spectre('cells'); time = r['time']
    for k, c in enumerate(C['case']):
        wrong = []
        for i, s in enumerate(x.split(' > ') for x in c['steps']):
            for p, want in zip(c['outputs'], s[1]):
                high = C['supplies'][c.get('levels', {}).get(p, 'VDD')]; v = compare.interp((i + 0.98) * step, time, r[f'c{k}_{p}'.lower()]); got = '1' if v > (1 - C['near']) * high else '0' if v < C['near'] * high else 'x'
                if want != got and not (want == 'x' and p != 'pad'): wrong.append(f'step {i + 1} ({s[0]}): {p} = {v:.3f} V, expected {want}')
        print(f'{c["cell"]}: {len(c["steps"]) } steps, {"right" if not wrong else "; ".join(wrong)}'); bad += wrong
    rise, fall = table(d['cell'], 'cell_rise'), table(d['cell'], 'cell_fall'); half = d['vdd'] / 2; v = r['d_in']
    for k, pf in enumerate(d['loads']):
        out = r[f'd_{k}']; row, col = rise[0].index(d['slew']), rise[1].index(pf); tf = (crossing(time, out, half, False, 5e-9) - crossing(time, v, half, True, 5e-9)) * 1e9; tr = (crossing(time, out, half, True, 15e-9) - crossing(time, v, half, False, 15e-9)) * 1e9
        a, b = fall[2][row][col], rise[2][row][col]; e = [tf / a - 1, tr / b - 1]; bad += [f'delay at {pf} pF'] * (not all(abs(x) <= d['limit'] for x in e))
        print(f'{d["cell"]}, load {pf * 1000:g} fF, slew {d["slew"]} ns: falling {tf * 1000:.1f} ps, IHP\'s file {a * 1000:.1f} ps, {e[0] * 100:+.1f} %; rising {tr * 1000:.1f} ps, IHP\'s file {b * 1000:.1f} ps, {e[1] * 100:+.1f} %')
    L = f'{W}/run/cells/check/{C["memory"]["library"]}/all/spectre/schematic/netlist/input.scs'; bad += memory(subcircuits(L))
    print('FAIL  cells in Spectre: ' + '; '.join(bad) if bad else 'PASS  cells in Spectre'); sys.exit(bool(bad))
main()
