"""make calibre: Calibre DRC with the converted rules against KLayout with IHP's own decks, on IHP's own error patterns. Both must mark the same
places, rule by rule. A rule that no pattern breaks is listed as not exercised, never as passed. Where they differ, config/calibre.toml must give the reason: a
change to IHP's deck with which it marks what Calibre marks (checked), or the exact number of marks. Anything else fails.
drc_test.py [--deck name ...] [--again] [layout ...]: some of them only. The results go below $RUN (default: $WORK/run)."""
import argparse, glob, json, os, shutil, sys
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from fnmatch import fnmatchcase
from calibre import C, HERE, UP, box, calibre, convert, klayout, outside, read_calibre, read_klayout, tops, unmatched
D = C['drc']; T = (os.environ.get('RUN') or os.environ['WORK'] + '/run') + '/calibre/drc'
A = argparse.ArgumentParser(); A.add_argument('layouts', nargs='*'); A.add_argument('--again', action='store_true', help='compare the results that are there'); A.add_argument('--deck', action='append', choices=[d['name'] for d in D['decks']]); A = A.parse_args()
DECKS = [d for d in D['decks'] if not A.deck or d['name'] in A.deck]; ONLY = set(A.layouts)
OUT = ('ref', 'ours', 'missing', 'extra', 'missing_at', 'extra_at', 'changed', 'by_ihp'); OWN = {p['name'] for p in D['patterns']}
def explained(x, found):
    return found and [found['missing'], found['extra']] == [x.get('missing', 0), x.get('extra', 0)] and {p[0] for p in found['missing_at'] + found['extra_at']} == set(x['layouts'])
def compare(d, n, reference='ref'):
    """{rule: (marks of KLayout, of Calibre, how many the other does not have, examples)}; for a deck compared by area: the um2 that the other does not cover"""
    f = f'{T}/{d["name"]}/{n}'; area = d.get('compare') == 'area'; ours = read_calibre(f + '/db', list if area else box); ref = read_klayout(f'{f}/{reference}.lyrdb', list if area else box); out = {}
    for r in set(ours) | set(ref):
        a, b = ref.get(r, []), ours.get(r, [])
        if area: m, e = round(outside(a, b), 3), round(outside(b, a), 3); at = a[:1] if m else [], b[:1] if e else []
        else: m, e = (unmatched(x, y, D['near']) for x, y in ((a, b), (b, a))); at = m[:3], e[:3]; m, e = len(m), len(e)
        out[r] = len(a), len(b), m, e, *([(n, *p) for p in x] for x in at)
    return out
def settle(d, n, first, second):
    """one layout: the comparison with IHP's deck, and in its place the one with the changed deck for a rule that a change names. The changed deck has to
    agree in all other rules as well"""
    out = {}
    for r, x in first.items():
        y = second.get(r, x) if second else x; differs = any(x[2:4]); why = [i for i, c in enumerate(d.get('changes', [])) if differs and any(fnmatchcase(r, g) for g in c['rules'])]
        out[r] = *((*x[:2], *y[2:]) if why or any(y[2:4]) and not differs else x), why, [n] if n not in OWN and (x[0] or x[1]) else []
    return out
def cases():
    """{name: (file, top cell)}; a file with several top cells is as many layouts"""
    files = [f for p in D['cases'] for f in sorted(glob.glob(f'{UP}/{p}'))]; c = {}
    for p in D['patterns']:
        files.append(f'{T}/{p["name"]}.gds'); klayout(HERE + '/patterns.rb', deck=f'{UP}/{next(d for d in D["decks"] if d["name"] == p["deck"])["deck"]}', out=files[-1], **({'table': f'{HERE}/../{p["table"]}'} if 'table' in p else {}))
    for f in files:
        n = os.path.basename(f)[:-4]; t = tops(f); c.update({n if len(t) == 1 else f'{n}-{x}': (f, x) for x in t})
    return {n: x for n, x in c.items() if not ONLY or n in ONLY or n.split('-')[0] in ONLY}
def prepare(todo, files):
    # IHP's density layouts hold shapes without area, on which Calibre stops; KLayout passes over them, so they are a warning here
    for d in DECKS: print(f'{d["name"]}:', convert(d, f'{T}/{d["name"]}.svrf').strip().split('\n')[-1])
    for d, n in todo:
        f = f'{T}/{d["name"]}/{n}'; os.makedirs(f)
        open(f + '/run.svrf', 'w').write(f'LAYOUT PATH "{files[n][0]}"\nLAYOUT PRIMARY "{files[n][1]}"\nLAYOUT SYSTEM GDSII\nPRECISION 1000\nDRC RESULTS DATABASE "db" ASCII\n'
            f'DRC SUMMARY REPORT "sum"\nDRC MAXIMUM RESULTS {D["max_results"]}\nDRC MAXIMUM VERTEX ALL\n'
            f'LAYOUT INPUT EXCEPTION SEVERITY POLYGON_DEGENERATE 1\nINCLUDE "{T}/{d["name"]}.svrf"\n')
def changed(d):
    """a copy of IHP's deck with the changes of config/calibre.toml; the copy looks for its other files where the original is"""
    top = os.path.dirname(f'{UP}/{d["deck"]}'); new = f'{T}/{d["name"]}-changed'; shutil.rmtree(new, ignore_errors=True); edits = [e for c in d['changes'] for e in c['edits']]
    for f in (f for g in ('*.drc', 'rule_decks/**/*.drc') for f in glob.glob(f'{top}/{g}', recursive=True)):
        k = os.path.relpath(f, top); text = open(f).read().replace('__FILE__', repr(f))
        for e in edits:
            if e.get('file', os.path.basename(d['deck'])) != k: continue
            if text.count(e['line']) != 1: raise SystemExit(f'{f}: the line to change is not there once: {e["line"]}')
            text = text.replace(e['line'], e['new'])
        os.makedirs(os.path.dirname(f'{new}/{k}'), exist_ok=True); open(f'{new}/{k}', 'w').write(text)
    return f'{new}/{os.path.basename(d["deck"])}'
def reference(d, n, files, deck, out):
    f = f'{T}/{d["name"]}/{n}/{out}'
    klayout(deck, before=[HERE + '/nets.rb'], input=files[n][0], topcell=files[n][1], report=f + '.lyrdb', log=f + '.log', threads=1, **{**d['switches'], **d.get('reference', {})})
def run(todo, files):
    with ThreadPoolExecutor(D['reference_jobs'] + 1) as ex:
        c = ex.submit(calibre, T, {f'{d["name"]}/{n}': 'calibre -drc -hier run.svrf' for d, n in todo})
        list(ex.map(lambda j: reference(*j, files, f'{UP}/{j[0]["deck"]}', 'ref'), todo)); c.result()
    for d, n in todo:
        if not os.path.exists(f'{T}/{d["name"]}/{n}/db'): raise SystemExit(f'{d["name"]}, {n}: Calibre wrote no results\n' + open(f'{T}/{d["name"]}/{n}/log').read()[-800:])
def report(d, rules, layouts):
    """prints how a deck did; returns whether all is well"""
    name = d['name']; used = {r: x for r, x in rules.items() if x['ref'] or x['ours']}; bad = {r: x for r, x in used.items() if x['missing'] or x['extra']}
    known = {x['rule']: x for x in D['explained'] if x['deck'] == name and explained(x, bad.get(x['rule']))}
    settled = {r for r, x in used.items() if x['changed'] and (r not in bad or r in known)}
    print(f'{name}: {len(rules)} rules, {len(used)} triggered on {layouts} layouts: {len(used) - len(bad.keys() | settled)} mark the same places, {len(known.keys() | settled)} differ as explained, {len(bad) - len(known)} differ')
    for i, c in enumerate(d.get('changes', [])):
        r = sorted(r for r in settled if i in used[r]['changed'])
        if r: print(f'  {" ".join(r)}: as IHP\'s deck with a change: {c["why"]}')
    for r, x in known.items(): print(f'  {r}: explained, {bad.pop(r) and x["why"]}')
    unit = ' um2' if d.get('compare') == 'area' else ''
    for r, x in sorted(bad.items()): print(f'  {r}: KLayout {x["ref"]}, Calibre {x["ours"]}; missing {x["missing"]}{unit} {x["missing_at"][:1]}; extra {x["extra"]}{unit} {x["extra_at"][:1]}')
    own = sorted(r for r, x in used.items() if not x['by_ihp'])
    if own: print('  triggered only by the patterns of this kit:', ' '.join(own) if len(own) < 50 else f'{len(own)} rules, those in {T}/{name}.json with nothing at "by_ihp"')
    print('  not triggered:', ' '.join(sorted(set(rules) - set(used))) or '-')
    return bool(used) and not bad
if __name__ == '__main__':
    os.makedirs(T, exist_ok=True); files = cases(); todo = [(d, n) for d in DECKS for n in files]; ok = True
    if not A.again:
        for d in DECKS: shutil.rmtree(f'{T}/{d["name"]}', ignore_errors=True)
        prepare(todo, files); run(todo, files)
    with ProcessPoolExecutor(D['reference_jobs']) as ex, ThreadPoolExecutor(D['reference_jobs']) as threads:
        first = list(ex.map(compare, *zip(*todo))); again = [i for i, x in enumerate(first) if todo[i][0].get('changes') and any(v[2] or v[3] for v in x.values())]
        new = {d['name']: changed(d) for d in DECKS if d.get('changes')}; list(threads.map(lambda i: reference(*todo[i], files, new[todo[i][0]['name']], 'changed'), again))
        second = dict(zip(again, ex.map(compare, *zip(*(todo[i] for i in again)), ['changed'] * len(again)))) if again else {}
    found = [settle(*j, x, second.get(i)) for i, (j, x) in enumerate(zip(todo, first))]
    for d in DECKS:
        rules = {}
        for (e, n), out in zip(todo, found):
            for r, v in out.items() if e is d else ():
                x = rules.setdefault(r, {k: type(y)() for k, y in zip(OUT, v)})
                for k, y in zip(OUT, v): x[k] += y
        json.dump(rules, open(f'{T}/{d["name"]}.json', 'w'), indent=0); ok &= report(d, rules, len(files))
    print('PASS  Calibre DRC' if ok else 'FAIL  Calibre DRC'); sys.exit(not ok)
