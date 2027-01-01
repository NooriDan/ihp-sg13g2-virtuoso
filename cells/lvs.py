#!/usr/bin/env python3
"""make cells-lvs: LVS of every cell: the layout from Virtuoso against the netlist from Virtuoso, the whole cell at once, with Calibre where it is present and with IHP's KLayout deck,
and as the reference IHP's own GDS and CDL files with the same KLayout deck. A cell that Calibre does not match
is compared again with the rules of lvs_second, where the library has them, and both numbers are printed. A cell that still does not match has to be listed in config/cells.toml with its reason
and with the lines of Calibre's report that are expected (calibre); any other difference fails.
lvs.py <library> [cell ...]"""
import glob, json, os, re, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, HERE + '/../gen', HERE + '/../calibre']
import read
from conf import LIB, load, site
W = site('WORK'); L = sys.argv[1]; C = load('cells'); c = C['library'][L]; D = f'{W}/run/cells/check/{L}'; T = D + '/lvs'; KIT = f'{W}/run/build/{LIB}'
info = json.load(open(f'{W}/gen/cells/{L}/cells.json')); cells = sys.argv[2:] or c.get('lvs') or info['tops']
DECK = KIT + '/klayout/tech/lvs/sg13g2.lvs'; env = dict(os.environ, KLAYOUT_HOME=W + '/klhome', QT_QPA_PLATFORM='offscreen')
def klayout(cell, gds, cdl, tag):
    d = f'{T}/{cell}.{tag}'
    p = subprocess.run([site('KLAYOUT_BIN'), '-b', '-r', DECK, '-rd', f'input={gds}', '-rd', f'topcell={cell}', '-rd', f'schematic={cdl}', '-rd', f'report={d}.lvsdb', '-rd', f'target_netlist={d}.ext', '-rd', 'run_mode=deep', '-rd', 'thr=1'],
                       capture_output=True, text=True, env=env, cwd=T)
    open(d + '.log', 'w').write(p.stdout + p.stderr); return 'match' if 'Congratulations! Netlists match' in p.stdout + p.stderr else 'differs'
def prepare(gds, cdl, tag):
    """the wire pieces that IHP marks as resistors in the memories have other widths in the layout than in the netlist, and IHP's deck calls them by another name
    than the netlist: here both sides take them as plain wire (config/cells.toml, without_resistors)"""
    if not c.get('without_resistors'): return gds, cdl
    new = f'{T}/{tag}'; subprocess.run([site('KLAYOUT_BIN'), '-b', '-r', HERE + '/wires.py', '-rd', f'input={gds}', '-rd', f'output={new}.gds', '-rd', f'layers={",".join(c["without_resistors"])}'], check=True, env=env)
    open(new + '.cdl', 'w').write(read.short(open(cdl).read(), C['memory']['wire_resistor'])); return new + '.gds', new + '.cdl'
def calibre(todo, gds, cdl, folder=T, extra=()):
    import source
    from calibre import calibre as run
    os.makedirs(folder, exist_ok=True); open(folder + '/src.spi', 'w').write(source.convert(open(cdl).read())); out = {}
    for n in todo:
        os.makedirs(f'{folder}/{n}'); open(f'{folder}/{n}/run.svrf', 'w').write(''.join(l + '\n' for l in extra) + f'LAYOUT PATH "{gds}"\nLAYOUT PRIMARY "{n}"\nLAYOUT SYSTEM GDSII\nLAYOUT CASE YES\nSOURCE PATH "{folder}/src.spi"\nSOURCE PRIMARY "{n}"\nSOURCE SYSTEM SPICE\nSOURCE CASE YES\nPRECISION 1000\nLVS REPORT "report"\nINCLUDE "{KIT}/calibre/lvs.svrf"\n')
    run(folder, {n: 'calibre -spice lay.spi -lvs -hier run.svrf' for n in todo})
    for n in todo:
        f = f'{folder}/{n}/report'; t = open(f, errors='replace').read() if os.path.exists(f) else ''; out[n] = 'match' if re.search(r'#\s+CORRECT\s+#', t) else 'differs' if re.search(r'#\s+INCORRECT\s+#', t) else 'not compared' if t else 'no report'
    return out
def difference(folder):
    """what Calibre's report says is wrong: its errors and its list of incorrect objects, without the numbers that Calibre gives to nets and places"""
    t = open(folder + '/report', errors='replace').read(); wrong = re.search(r'INCORRECT OBJECTS\n(.*?)INFORMATION AND WARNINGS', t, re.S); lines = [' '.join(l.split()) for l in (wrong[1] if wrong else '').split('\n')]
    lines = [re.sub(r'\bNet \d+\b', 'Net', re.sub(r'\bX\d+/', 'X/', l)) for l in lines if re.search(r'\w', l) and not re.match(r'LEGEND|ne = |circuit, but|DISC#', l)]
    return sorted({' '.join(l.split()) for l in re.findall(r'(?m)^ *Error: .*', t)}) + lines
def main():
    shutil.rmtree(T, ignore_errors=True); os.makedirs(T); gds, cdl = prepare(D + '/vir.gds', D + '/all.cdl', 'ours'); origin = {n: o for n, o in info['origin'].items()}
    def reference(n):
        f, old = origin[n]; g = f'{site("IHP")}/{c["gds"]}'.replace('*', os.path.splitext(os.path.basename(f))[0]); return klayout(n, *prepare(g, f, 'ihp_' + n), 'ihp')
    netlist = {n: read.count(read.cdl(open(cdl).read()), n) for n in cells}
    with ThreadPoolExecutor(int(site('LVS_JOBS', 6))) as ex: ours = dict(zip(cells, ex.map(lambda n: klayout(n, gds, cdl, 'ours'), cells))); ihp = dict(zip(cells, ex.map(reference, cells)))
    have = os.path.exists(site('CALIBRE_ENV')); cal = calibre(cells, gds, cdl) if have else {}
    s = c.get('lvs_second'); again = [n for n in cells if cal.get(n) == 'differs'] if s else []; second = calibre(again, gds, cdl, T + '/second', s['rules']) if again else {}
    if not have: print('no Calibre here (CALIBRE_ENV): KLayout only')
    why = {n: e for e in c.get('lvs_explained', []) for n in cells if any(re.fullmatch(p, n) for p in e['cells'])}; bad = []
    json.dump({n: dict(calibre=cal.get(n), second=second.get(n), klayout=ours[n], ihp=ihp[n]) for n in cells}, open(D + '/lvs.json', 'w'), indent=1)
    for what, r in (('Calibre', cal), ('KLayout', ours), ("KLayout on IHP's own files", ihp)):
        if r: print(f'{L}, {what}: {sum(v == "match" for v in r.values())} of {len(cells)} cells match')
    if second: print(f'{L}, Calibre again with {"; ".join(s["rules"])}: {sum(v == "match" for v in second.values())} of {len(again)} cells match. Why: {s["why"]}')
    def devices(f): return sum(l[:1] in tuple('MRCDQXmrcdqx') for l in open(f)) if os.path.exists(f) else -1
    bare = [n for n in cells if not netlist[n] and ours[n] == ihp[n] and cal.get(n) in (None, 'not compared') and devices(f'{T}/{n}.ours.ext') == 0]
    if bare: print(f'  {len(bare)} cells hold no device, neither in the netlist nor in the layout, so there is nothing to compare: {" ".join(bare)}')
    for n in cells:
        if n in bare: continue
        last = second.get(n, cal.get(n, 'match')); wrong = difference(f'{T}/{"second/" * (n in second)}{n}') if last == 'differs' else []
        good = last == 'match' or last == 'differs' and wrong == why.get(n, {}).get('calibre')
        if good and (ours[n] == 'match' or ours[n] == ihp[n] and (n in why or second.get(n) == 'match')): continue
        bad.append(n); print(f'  {n}: Calibre {last if cal else "-"}, KLayout {ours[n]}, IHP\'s files {ihp[n]}')
        for l in wrong[:30]: print('    ', l)
    for e in c.get('lvs_explained', []):
        l = [n for n in why if why[n] is e and n not in bad and 'differs' in (cal.get(n), ours[n])]
        if l: print(f'  explained, {len(l)} cells: {e["why"]}: {" ".join(l)}')
    print(f'{"FAIL" if bad else "PASS"}  {L} LVS'); sys.exit(bool(bad))
main()
