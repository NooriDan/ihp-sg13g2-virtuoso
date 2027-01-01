#!/usr/bin/env python3
"""make cells-drc: the design rules on every cell of a library, each standing alone, with IHP's KLayout deck and with Calibre where it is present. The layouts are
IHP's own, so what is found here IHP's cells have as well; any mark fails. drc.py <library>"""
import collections, json, os, re, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, HERE + '/../gen', HERE + '/../calibre']
from calibre import read_klayout
from conf import LIB, load, site
W = site('WORK'); L = sys.argv[1]; c = load('cells')['library'][L]; D = f'{W}/run/cells/check/{L}'; T = D + '/drc'; KIT = f'{W}/run/build/{LIB}'; env = dict(os.environ, KLAYOUT_HOME=W + '/klhome', QT_QPA_PLATFORM='offscreen')
def main():
    shutil.rmtree(T, ignore_errors=True); os.makedirs(T + '/calibre'); open(T + '/list', 'w').write('\n'.join(c.get('drc') or open(D + '/list').read().split()) + '\n'); K = [site('KLAYOUT_BIN'), '-b', '-r']
    subprocess.run([*K, HERE + '/chip.py', '-rd', f'input={D}/vir.gds', '-rd', f'cells={T}/list', '-rd', f'output={T}/chip.gds'], check=True, env=env); at = json.load(open(T + '/chip.json')); found = {}
    with open(T + '/klayout.log', 'w') as log: subprocess.run([*K, KIT + '/klayout/tech/drc/ihp-sg13g2.drc', '-rd', f'input={T}/chip.gds', '-rd', 'topcell=chip', '-rd', f'report={T}/klayout.lyrdb', '-rd', f'log={T}/k.log', '-rd', 'run_mode=deep', '-rd', 'threads=4', '-rd', 'no_recommended=true'], env=env, stdout=log, stderr=log)
    if os.path.exists(T + '/klayout.lyrdb'): found['KLayout'] = read_klayout(T + '/klayout.lyrdb')
    if os.path.exists(site('CALIBRE_ENV')):
        open(T + '/go.csh', 'w').write(f'source {site("CALIBRE_ENV")}\npython3 {KIT}/calibre/run.py drc {T}/chip.gds chip {T}/calibre no_recommended antenna\n')
        r = subprocess.run([*site('EDA_SH', 'tcsh -f').split(), T + '/go.csh'], capture_output=True, text=True, stdin=subprocess.DEVNULL); open(T + '/calibre.log', 'w').write(r.stdout + r.stderr)
        if os.path.exists(T + '/calibre/drc.lyrdb'): found['Calibre'] = read_klayout(T + '/calibre/drc.lyrdb')
    else: print('no Calibre here (CALIBRE_ENV): KLayout only')
    want = ['KLayout'] + ['Calibre'] * os.path.exists(site('CALIBRE_ENV')); bad = [f'{t} wrote no results, see {T}' for t in want if t not in found]; seen = {}
    for tool, rules in found.items():
        for r, boxes in rules.items():
            per = collections.Counter(next((n for n, a in at.items() if a[0] - 10 < (b[0] + b[2]) / 2 < a[2] + 10 and a[1] - 10 < (b[1] + b[3]) / 2 < a[3] + 10), '?') for b in boxes); seen.setdefault(r, {})[tool] = per
    for r, t in sorted(seen.items()):
        names = sorted(set().union(*t.values())); bad.append(f'  {r}: ' + ', '.join(f'{k} {sum(v.values())} marks' for k, v in t.items()) + f' in {len(names)} cells: {" ".join(names[:12])}')
    json.dump({r: {k: dict(v) for k, v in t.items()} for r, t in seen.items()}, open(D + '/drc.json', 'w'), indent=1); dirty = set().union(*(v for t in seen.values() for v in t.values())) if seen else set()
    print(f'{L}: {len(at) - len(dirty)} of {len(at)} cells are free of errors when they stand alone, with {" and ".join(found)}; density is left out, it is a matter of the whole chip')
    for b in bad: print(b)
    print(f'{"FAIL" if bad else "PASS"}  {L} DRC'); sys.exit(bool(bad))
main()
