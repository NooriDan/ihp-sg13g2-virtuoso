"""The schematic for Calibre: a CDL netlist from Virtuoso, with each device of config/calibre.toml as Calibre compares it.
python3 calibre/source.py in.cdl out.spi"""
import json, os, re, sys
f = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lvs.json')
if os.path.exists(f): C = json.load(open(f))              # the copy in the library brings its settings along
else: from calibre import C
L = C['lvs']; UNIT = dict(f=1e-15, p=1e-12, n=1e-9, u=1e-6, m=1e-3, k=1e3)
def number(v):
    m = re.fullmatch(r'([-+.\d]+(?:e[-+]?\d+)?)([a-zA-Z]?)\w*', v)
    return float(m[1]) * UNIT.get(m[2], 1) if m else v
def device(line):
    """the lines for one line of the netlist, None if it holds no device of this kit"""
    w = line.split(); model = next((x for x in w[1:] if x in L['mos']['models'] or x in L['devices']), None)
    if not model: return None
    p = {k: number(v) for k, v in (x.split('=', 1) for x in w if '=' in x)}; nets = w[1:w.index(model)]
    if model in L['mos']['models']: return [f'{w[0]} {" ".join(nets)} {model} W={p["w"]:g} L={p["l"]:g} M={p.get("m", 1):g}']
    d = L['devices'][model]; n = 1
    for k in d.get('count', []): n *= int(p.get(k, 1))
    if len(nets) != len(d['pins']): raise SystemExit(f'{w[0]}: {model} has {len(nets)} nets, {len(d["pins"])} expected')
    known = {**d.get('defaults', {}), **p}; vals = ' '.join(f'{k}={eval(e, {}, known):.6g}' for k, e in d.get('compare', {}).items())
    return [f'X{w[0]}{f"_{i}" if i else ""} {" ".join(nets)} {model} {vals}'.rstrip() for i in range(n)]
def cell(line):
    """the subcircuit an X line calls"""
    return [x for x in line.split()[1:] if '=' not in x and x[0] != '$'][-1]
def filled(lines):
    """without the instances of subcircuits that hold no device (filler cells): Calibre takes an empty subcircuit for a device and misses it in the layout"""
    body = {}; name = None; bare = set()
    for l in lines:
        w = l.split(); k = w[0].upper() if w else ''
        if k == '.SUBCKT': name = w[1]; body[name] = []
        elif k == '.ENDS': name = None
        elif name and l.strip() and l[0] not in '*.': body[name].append(l)
    while more := {n for n, b in body.items() if n not in bare and n not in L['devices'] and all(l[0] in 'xX' and cell(l) in bare for l in b)}: bare |= more
    return [l for l in lines if not (l[:1] in ('x', 'X') and cell(l) in bare)]
def convert(text):
    out = []
    for l in filled(re.sub(r'\n\+', ' ', text).split('\n')):
        out += [l] if not l or l[0] in '*.' else device(l) or [l]
    return ''.join(f'.SUBCKT {m} {" ".join(d["pins"])}\n.ENDS\n' for m, d in L['devices'].items()) + '\n'.join(out) + '\n'
def statements():
    """what Calibre is asked to compare"""
    T = L['compare']; t = T['tolerance']; s = list(T['statements'])
    s += [f'TRACE PROPERTY M({m}) {k} {k} {t}' for m in L['mos']['models'] for k in 'WL']
    s += [f'LVS REDUCE {m} SERIES PLUS MINUS [ EFFECTIVE w, l w = MIN(w) l = SUM(l) ]' for m in T['series']]
    s += [f'TRACE PROPERTY {m} {k} {k} {t}' for m, d in L['devices'].items() for k in d.get('compare', {})]
    return '\n'.join(s) + '\n'
def here(folder='.'):
    """for the runset of Calibre Interactive: converts the netlists that Virtuoso just wrote into the run folder; one that is converted already stays"""
    mark = '* converted for Calibre\n'
    for f in os.listdir(folder):
        if f.endswith('.src.net'):
            t = open(os.path.join(folder, f)).read()
            if not t.startswith(mark): open(os.path.join(folder, f), 'w').write(mark + convert(t))
if __name__ == '__main__': here() if sys.argv[1:] == ['--here'] else open(sys.argv[2], 'w').write(convert(open(sys.argv[1]).read()))
