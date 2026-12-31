"""puts Calibre's rules for DRC and LVS, their runner and the runsets for Calibre Interactive (the Calibre menu) into the library: library.py <library folder>"""
import json, os, shutil, sys
from calibre import C, HERE, convert
import source
out = sys.argv[1] + '/calibre'; shutil.rmtree(out, ignore_errors=True); os.makedirs(out)
for d in C['drc']['decks']: convert(d, f'{out}/drc_{d["name"]}.svrf')
convert('lvs', out + '/lvs.svrf'); t = open(out + '/lvs.svrf').read(); open(out + '/lvs.svrf', 'w').write(source.statements() + t)
for n, r in C['runsets'].items(): open(f'{out}/{n}.runset', 'w').write(''.join(f'*{k}: {v}\n' for k, v in r.items()))
json.dump({'lvs': {k: C['lvs'][k] for k in ('mos', 'devices', 'compare')}}, open(out + '/lvs.json', 'w'), indent=1)
for f in ('run.py', 'source.py'): shutil.copy(f'{HERE}/{f}', out)
print('Calibre rules in', out)
