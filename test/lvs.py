#!/usr/bin/env python3
"""LVS of every case with the kit's own KLayout deck: Virtuoso stream file against the Virtuoso CDL netlist.
make lvs CELLS=<case prefixes>"""
import sys, os, re, subprocess, json
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../gen'))
from conf import site, source
W = os.path.abspath(site('WORK')); only = sys.argv[1:]; R = W + '/run/build'; os.makedirs(R + '/lvs', exist_ok=True)
txt = re.sub(r'\n\+', ' ', open(R + '/sch/all.cdl').read())
lines = {}
for l in txt.split('\n'):
    m = re.match(r'(\w)((\w+?)__(\d+)) (.*)', l)
    if m: lines[m.group(2)] = l
deck = source(os.path.abspath(site('IHP')), 'klayout') + '/tech/lvs/sg13g2.lvs'
env = dict(os.environ, KLAYOUT_HOME=W + '/klhome', QT_QPA_PLATFORM='offscreen')
def read_ext(f):
    return re.sub(r'\n\+', ' ', open(f).read()).split('\n')
def run(c, gds='vir', tag=''):
    l = lines[c]; nets = [n for n in l.split()[1:] if '_T_' in n]
    d = f'{R}/lvs/{c}{tag}'
    open(d + '.cdl', 'w').write(f'* {c}\n.SUBCKT {c}{tag if tag == "_pins" else ""} {" ".join(nets)}\n{l}\n.ENDS\n')
    p = subprocess.run([site('KLAYOUT_BIN', 'klayout'), '-b', '-r', deck, '-rd', f'input={R}/{gds}.gds', '-rd', f'topcell={c}{tag if tag == "_pins" else ""}', '-rd', f'schematic={d}.cdl', '-rd', f'report={d}.lvsdb',
                        '-rd', f'target_netlist={d}.ext', '-rd', 'run_mode=deep', '-rd', 'thr=1', '-rd', 'ignore_top_ports_mismatch=true'], capture_output=True, text=True, env=env, cwd=R + '/lvs')
    o = p.stdout + p.stderr; open(d + '.log', 'w').write(o)
    ok = 'Congratulations! Netlists match' in o or 'INFO : Congratulations' in o
    ext = ' | '.join(x for x in read_ext(d + '.ext') if x and x[0] not in '*.') if os.path.exists(d + '.ext') else o[-300:]
    return c, ok, l, ext
has = json.load(open(R + '/xor.json'))                                       # cells without layout are only netlisted
for c in lines:
    if c not in has: print('netlist only:', re.sub(r'\S+_T_', '', lines[c]))
cs = [c for c in lines if c in has if not only or any(c.startswith(o) for o in only)]
with ThreadPoolExecutor(int(site('NG_JOBS', 12))) as ex:
    res = list(ex.map(run, cs))
    bad = [r for r in res if not r[1]]
    ref = {r[0]: r for r in ex.map(lambda r: run(r[0], 'ref', '.ref'), bad)}      # the same netlist against the original KLayout layout
def strip(e):                                    # device models and values, without the arbitrary net and device numbers
    return sorted(' '.join(x for x in l.split()[1:] if not x.startswith('\\$')) for l in e.split(' | '))
verdicts = {r[0]: 'match' if r[1] else 'as original' if not ref[r[0]][1] and strip(ref[r[0]][3]) == strip(r[3]) else 'DIFFERENT' for r in res}
json.dump(verdicts, open(R + '/lvs.json', 'w'), indent=1)
print('LVS match', sum(r[1] for r in res), 'of', len(res), '| mismatch, and the original layout extracts identically:',
      sum(not ref[r[0]][1] and strip(ref[r[0]][3]) == strip(r[3]) for r in bad))
for c, ok, l, e in bad:
    print('--', c, 'original:', 'match' if ref[c][1] else 'mismatch', 'same extraction' if strip(ref[c][3]) == strip(e) else 'OTHER EXTRACTION',
          '\n   sch', re.sub(r'\S+_T_', '', l)[:150], '\n   lay', e[:230])

# --- terminals: in the _pins cells every layout terminal carries a label with its name; terminals.py compares them
# with the schematic, terminal by terminal, in KLayout's LVS result.
with ThreadPoolExecutor(int(site('NG_JOBS', 12))) as ex:
    list(ex.map(lambda c: run(c, tag='_pins'), [c for c in cs if c.endswith('__0')]))
if os.path.exists(R + '/terminals.json'): os.remove(R + '/terminals.json')
subprocess.run([site('KLAYOUT_BIN', 'klayout'), '-b', '-r', os.path.dirname(os.path.abspath(__file__)) + '/terminals.py', '-rd', f'dir={R}/lvs', '-rd', f'out={R}/terminals.json'], env=env)

# --- transistors with several fingers: the test layout leaves the fingers unwired, so check count, width and length
n = bad_f = 0
num = lambda v: float(re.match(r'[-\d.e]+', v)[0]) * {'u': 1, 'n': 1e-3}.get(v[-1], 1e6)
for c, ok, l, e in bad:
    p = dict(x.split('=') for x in l.split() if '=' in x)
    if l[0] != 'M' or int(p['ng']) < 2: continue
    n += 1; ds = [dict(x.split('=') for x in d.split() if '=' in x) for d in e.split(' | ') if d[0] == 'M']
    if len(ds) != int(p['ng']) or any(abs(num(d['L']) - num(p['l'])) > 2e-3 or abs(num(d['W']) - num(p['w']) / len(ds)) > 6e-3 for d in ds):
        bad_f += 1; print('FINGERS', c, p, [(d['W'], d['L']) for d in ds])
print('multi-finger transistors: count, width and length right in', n - bad_f, 'of', n)
wrong = [f'{c}: another extraction than the original layout' for c, v in verdicts.items() if v == 'DIFFERENT'] + (['fingers'] if bad_f else [])
t = json.load(open(R + '/terminals.json')) if os.path.exists(R + '/terminals.json') else {}
wrong += [f'terminals of {c}: {v}' for c, v in t.items() if v == 'WRONG'] + ([] if t else ['no result for the terminals'])
print('FAIL  LVS: ' + '; '.join(wrong) if wrong else 'PASS  LVS'); sys.exit(bool(wrong))
