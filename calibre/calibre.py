"""Shared by the Calibre checks: converting IHP's deck, starting Calibre, reading result files."""
import os, re, struct, subprocess, sys
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../gen'))
from conf import load, site
C = load('calibre'); HERE = os.path.dirname(os.path.abspath(__file__)); UP = site('IHP')
C['drc'].update({k: v for k, v in C['drc']['decks'][0].items() if k != 'name'})      # "drc" alone is the first deck, the main one
KL = dict(os.environ, KLAYOUT_HOME=site('WORK') + '/klhome', QT_QPA_PLATFORM='offscreen')

def klayout(script, before=(), **rd):
    a = [x for f in before for x in ('-rm', f)] + [x for k, v in rd.items() for x in ('-rd', f'{k}={v}')]
    r = subprocess.run([site('KLAYOUT_BIN', 'klayout'), '-b', '-r', script, *a], env=KL, capture_output=True, text=True, timeout=C['run']['timeout'])
    if r.returncode or 'ERROR' in r.stderr: raise SystemExit(f'KLayout failed on {rd}\n' + (r.stdout + r.stderr)[-1500:])
    return r.stdout

def convert(d, out):
    """d: a deck of config/calibre.toml, or the name of its table"""
    d = C[d] if isinstance(d, str) else d
    return klayout(HERE + '/convert.rb', deck=f'{UP}/{d["deck"]}', out=out, sum=d.get('replaced', ''), switches=','.join(f'{k}={v}' for k, v in d['switches'].items()),
                   vias=','.join(f'{k}:{v}' for k, v in d.get('vias', {}).items()))

def calibre(folder, commands):
    """runs csh lines side by side, C[run].jobs at a time, each in its own subfolder; {name: line}"""
    n = int(os.environ.get('CALIBRE_JOBS') or C['run']['jobs']); lanes = [list(commands.items())[i::n] for i in range(n)]; ps = []
    for i, lane in enumerate(l for l in lanes if l):
        f = f'{folder}/lane_{lane[0][0].replace("/", "-")}.csh'
        open(f, 'w').write(f'source {site("CALIBRE_ENV")}\n' + ''.join(f'cd {folder}/{k}\ntimeout {C["run"]["timeout"]} {v} >& log\n' for k, v in lane))
        ps.append(subprocess.Popen([*site('EDA_SH', 'tcsh -f').split(), f], stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT))
    for p in ps: p.wait()

def tops(gds):
    """the top cells of a GDS file"""
    d = open(gds, 'rb').read(); i = 0; names = []; used = set()
    while i + 4 <= len(d):
        n, t = struct.unpack('>HB', d[i:i + 3])
        if n < 4: break
        if t in (0x06, 0x12): (names.append if t == 6 else used.add)(d[i + 4:i + n].rstrip(b'\0').decode())
        i += n
    return [x for x in names if x not in used]

def outside(a, b):
    """the area of the polygons a (lists of corners) that no polygon of b covers"""
    ys = sorted({y for p in a + b for _, y in p}); s = 0.0
    def spans(l, y):                                              # where the horizontal line at y is inside
        r = []
        for p in l:
            e = [(p[i - 1], p[i]) for i in range(len(p)) if (p[i][1] > y) != (p[i - 1][1] > y)]
            x = sorted(q[0] + (t[0] - q[0]) * (y - q[1]) / (t[1] - q[1]) for q, t in e); r += zip(x[::2], x[1::2])
        return r
    for lo, hi in zip(ys, ys[1:]):
        u, v = spans(a, (lo + hi) / 2), spans(b, (lo + hi) / 2); xs = sorted({x for q in u + v for x in q})
        s += (hi - lo) * sum(r - l for l, r in zip(xs, xs[1:]) if any(p <= l and r <= q for p, q in u) and not any(p <= l and r <= q for p, q in v))
    return s

def box(p): x = [a for a, _ in p]; y = [b for _, b in p]; return min(x), min(y), max(x), max(y)

def read_klayout(f, shape=box):
    """{rule: [box in um]} of a KLayout report; shape=list: the corners themselves"""
    r = {}
    for it in ET.parse(f).getroot().find('items'):
        for v in it.find('values'):
            if not re.match('(polygon|box|edge|edge-pair):', v.text): continue        # remarks, properties
            n = re.findall(r'-?\d+(?:\.\d+)?(?:e-?\d+)?', v.text.split(':', 1)[1])
            r.setdefault(it.find('category').text.strip("'"), []).append(shape(list(zip(map(float, n[::2]), map(float, n[1::2])))))
    return r

def read_calibre(f, shape=box):
    """{rule: [box in um]} of a Calibre results file in ASCII"""
    L = open(f).read().split('\n'); unit = float(L[0].split()[1]); r = {}; i = 1
    while i < len(L) and L[i].strip():
        name = L[i]; count, _, texts = map(int, L[i + 1].split()[:3]); i += 2 + texts; r[name] = []
        for _ in range(count):
            kind, _, n = L[i].split()[:3]; i += 1; pts = []; k = int(n)
            while k:
                w = L[i].split(); i += 1
                if re.match(r'-?\d+$', w[0]): v = [int(x) / unit for x in w]; pts += zip(v[::2], v[1::2]); k -= 1
            r[name].append(shape(pts))
    return r

def unmatched(a, b, near):
    """the boxes of a that no box of b comes near to; b is sorted into tiles, its large boxes apart"""
    same = {tuple(round(x, 3) for x in q) for q in b}; a = [p for p in set(a) if tuple(round(x, 3) for x in p) not in same]
    if not a: return []
    S = 2.0; tiles = {}; large = []                               # um
    def cover(q): return ((i, j) for i in range(int((q[0] - near) // S), int((q[2] + near) // S) + 1) for j in range(int((q[1] - near) // S), int((q[3] + near) // S) + 1))
    def meet(p, q): return p[0] - near <= q[2] and q[0] - near <= p[2] and p[1] - near <= q[3] and q[1] - near <= p[3]
    for q in same:
        if (q[2] - q[0] + S) * (q[3] - q[1] + S) > 100 * S * S: large.append(q)
        else:
            for k in cover(q): tiles.setdefault(k, []).append(q)
    big = set(large); small = [q for q in same if q not in big] if any((p[2] - p[0] + S) * (p[3] - p[1] + S) > 100 * S * S for p in a) else []
    def hit(p):
        if any(meet(p, q) for q in large): return True
        if (p[2] - p[0] + S) * (p[3] - p[1] + S) > 100 * S * S: return any(meet(p, q) for q in small)
        return any(meet(p, q) for k in cover(p) for q in tiles.get(k, ()))
    return [p for p in a if not hit(p)]
