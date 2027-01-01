#!/usr/bin/env python3
"""make fill: fill (runtime/fill.py, which the menu runs) on the amplifier of the example and on a chip of 900 x 900 um that holds some of them inside a seal ring.
The fill keeps off the no-fill layers, brings no new DRC mark, brings every density into IHP's limits on the chip, and the amplifier still passes LVS.
FILL_GDS, FILL_CELL, FILL_CDL: a layout of your own in place of the two; its netlist is optional"""
import collections, json, os, re, shutil, subprocess, sys
P = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [P + '/gen', P + '/calibre']
from calibre import read_klayout
from conf import LIB, load, site
W = site('WORK'); T = W + '/run/fill'; KIT = f'{W}/run/build/{LIB}'; DRC = KIT + '/klayout/tech/drc'; bad = []; have = os.path.exists(site('CALIBRE_ENV')); env = dict(os.environ, KLAYOUT_HOME=W + '/klhome', QT_QPA_PLATFORM='offscreen')
def verdict(ok, text): print(f'  {"ok  " if ok else "FAIL"} {text}', flush=True); bad.extend([] if ok else [text])
def klayout(script, before=(), log='log', **rd):
    p = subprocess.run([site('KLAYOUT_BIN'), '-b', *before, '-r', script, *(x for k, v in rd.items() for x in ('-rd', f'{k}={v}'))], env=env, cwd=T, capture_output=True, text=True); open(f'{T}/{log}', 'w').write(p.stdout + p.stderr)
    if p.returncode: raise SystemExit(f'KLayout failed, see {T}/{log}\n' + (p.stdout + p.stderr)[-800:])
    return p.stdout + p.stderr
def calibre(kind, name, cell, *more):
    os.makedirs(f'{T}/{name}', exist_ok=True); f = f'{T}/{name}/{kind}.csh'; open(f, 'w').write(f'source {site("CALIBRE_ENV")}\npython3 {KIT}/calibre/run.py {kind} {T}/{name}.gds {cell} {T}/{name} {" ".join(more)}\n')
    return subprocess.run([*site('EDA_SH', 'tcsh -f').split(), f], capture_output=True, text=True, stdin=subprocess.DEVNULL).stdout
def marks(name, cell):
    """{(tool, rule): number of marks}, and the density rules of IHP's deck that fail"""
    n = collections.Counter(); klayout(DRC + '/ihp-sg13g2.drc', log=name + '.drc.log', input=f'{T}/{name}.gds', topcell=cell, report=f'{T}/{name}.lyrdb', run_mode='deep', threads=4, no_recommended='true')
    klayout(DRC + '/rule_decks/density.drc', log=name + '.density.log', input=f'{T}/{name}.gds', topcell=cell, report=f'{T}/{name}.density.lyrdb', threads=4)
    n.update({('KLayout', r): len(b) for r, b in read_klayout(f'{T}/{name}.lyrdb').items()})
    if have: calibre('drc', name, cell, 'no_recommended', 'antenna'); n.update({('Calibre', r): len(b) for r, b in read_klayout(f'{T}/{name}/drc.lyrdb').items()})
    return n, sorted(read_klayout(f'{T}/{name}.density.lyrdb'))
def one(name, cell, cdl, chip):
    """`name`.gds in the run folder is the layout without fill"""
    print(klayout(KIT + '/klayout/fill.py', before=[f'{T}/{name}.gds'], log=name + '.fill.log', cell=cell, out=f'{T}/{name}_fill.gds', shapes=f'{T}/{name}.shapes', table=f'{T}/{name}.txt') and open(f'{T}/{name}.txt').read())
    klayout(P + '/test/fill_merge.py', log=name + '.merge.log', layout=f'{T}/{name}.gds', fill=f'{T}/{name}_fill.gds', cell=cell, out=f'{T}/{name}_filled.gds', report=f'{T}/{name}.json'); r = json.load(open(f'{T}/{name}.json'))
    verdict(r['rectangles'] > 0 and not r['other'], f'{name}: {r["rectangles"]} rectangles, nothing else, on fill layers only'); verdict(not r['forbidden'], f'{name}: nothing on a no-fill area' + (f': {r["forbidden"]}' if r['forbidden'] else ''))
    (a, da), (b, db) = marks(name, cell), marks(name + '_filled', cell); new = {k: (a[k], v) for k, v in b.items() if v > a[k]}
    verdict(not new, f'{name}: DRC with {"KLayout and Calibre" if have else "KLayout"}, {sum(a.values())} marks without fill, {sum(b.values())} with it' + (f', new: {new}' if new else ''))
    print(f'       density rules that fail: {" ".join(da) or "none"} without fill, {" ".join(db) or "none"} with it')
    if chip: verdict(not db, f'{name}: every density rule holds with the fill')
    if cdl:
        t = klayout(KIT + '/klayout/tech/lvs/sg13g2.lvs', log=name + '.lvs.log', input=f'{T}/{name}_filled.gds', topcell=cell, schematic=cdl, report=f'{T}/{name}.lvsdb', target_netlist=f'{T}/{name}.ext', run_mode='deep', thr=4)
        verdict('Congratulations! Netlists match' in t, f'{name}: LVS with the fill, KLayout')
        if have: verdict(calibre('lvs', name + '_filled', cell, cdl).strip().endswith('\nMATCH') or open(f'{T}/{name}_filled/lvs_calibre.rep').read().count(' CORRECT ') > 0, f'{name}: LVS with the fill, Calibre')
def main():
    shutil.rmtree(T, ignore_errors=True); os.makedirs(T); own = os.environ.get('FILL_GDS')
    if own: shutil.copy2(own, T + '/own.gds'); one('own', os.environ['FILL_CELL'], os.environ.get('FILL_CDL'), False)
    else:
        o = load('ota')['cell']['name']; gds = W + '/run/ota/ota.gds'
        if not os.path.exists(gds): raise SystemExit(f'missing: {gds} (make ota OTA="sheets layout")')
        shutil.copy2(gds, T + '/amplifier.gds'); klayout(P + '/test/fill_chip.py', block=gds, cell=o, out=T + '/chip.gds'); one('amplifier', o, W + '/run/ota/ota.cdl', False); one('chip', 'chip', None, True)
    if not have: print('no Calibre here (CALIBRE_ENV): KLayout only')
    print(f'{"FAIL" if bad else "PASS"}  fill'); sys.exit(bool(bad))
main()
