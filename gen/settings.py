#!/usr/bin/env python3
"""config/kit.toml -> settings.il (what the SKILL code needs to know), and the files of IHP's that go into the library as they are."""
import json, os, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from conf import KIT, load, table as write
up, _, out = sys.argv[1:4]; table = lambda file, name, d: write(f'{out}/{file}', name, d, 'gen/settings.py'); L, M, A = KIT['library'], KIT['menu'], load('models')['ade']
table('settings.il', 'sgConf', dict(library=L['name'], title=L['title'], description=L['description'], modelFile=f'models/{A["library"]}.scs', sections=A['sections'],
      klayoutTech=os.path.basename(KIT['source']['layer_file']), klayout=M['klayout'], calibre=M['calibre'], python=M['python'], pdfViewer=M['pdf_viewer'], results=M['results'], grid=M['grid'], symbolText=KIT['symbol_text'], pvt=M['pvt'], fillCell=load('fill')['cell'], fillView=load('fill')['view'], fillGroups=[list(x) for x in load('fill')['group'].items()], rulesPdf=M['rules_pdf'], processPdf=M['process_pdf']))
X = load('example'); table('example.il', 'exConf', {**{k: X[k] for k in ('ring', 'analysis', 'pvt', 'montecarlo')}, 'variables': [list(x) for x in X['variables'].items()], 'outputs': X['outputs']['list']})
X = load('netlist_cases'); table('netlist_cases.il', 'ncConf', dict(variables=[list(x) for x in X['variables'].items()], child=X['child'], cases=[[x['name'], x['cell'], [list(y) for y in x['set'].items()]] for x in X['case']]))
for n in ('libInit.il',):
    t = open(f'{out}/{n}').read(); open(f'{out}/{n}', 'w').write(t.replace('@LIBRARY@', L['name']))
for c in KIT['copy']:
    a, b = f'{up}/{c["from"]}', f'{out}/{c["to"]}'; os.makedirs(b, exist_ok=True)
    shutil.copytree(a, b + os.path.basename(a), dirs_exist_ok=True) if os.path.isdir(a) else shutil.copy2(a, b)
F = load('fill'); shutil.copy2('runtime/fill.py', f'{out}/klayout/fill.py'); json.dump(F, open(f'{out}/klayout/fill.json', 'w'), indent=1)
for c in KIT['adapt']:
    f = f'{out}/{c["file"]}'; t = open(f, encoding='utf-8').read()
    if c.get('old', '') not in t: raise SystemExit(f'{f}: "{c["old"]}" is not there any more; see [[adapt]] in config/kit.toml')
    if 'old' in c: t = t.replace(c['old'], c['new'])
    open(f, 'w', encoding='utf-8').write((c['first'] + '\n' if 'first' in c else '') + t)
