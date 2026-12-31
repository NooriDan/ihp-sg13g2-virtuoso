"""config/devices.toml as the tables the generators use."""
from conf import load
_D = load('devices'); _dev = _D['device']
_have = lambda k: {c: d[k] for c, d in _dev.items() if k in d}
DEVICES = _have('pycell')                          # cell -> PyCell
FIXED = _have('fixed'); TERMMAP = _have('terminals')
HIDDEN = set(_D['form']['hidden']); HIDDEN_IN = {c: set(h) for c, h in _have('hidden').items()}
EXTRA = {c: [tuple(x) for x in e] for c, e in _have('extra').items()}
SYMBOLS = {c: dict(sym=d['symbol'], pins=d.get('pins', {}), letter=d['cdl']['letter'] or None, nodes=d['cdl']['nodes'].split(),
                   model=d['cdl']['model'], params=[tuple(p) for p in d['cdl']['params']]) for c, d in _dev.items() if 'symbol' in d}
SPECTRE = {c: (s['model'], s['nodes'].split(), [tuple(p) for p in s['params']]) for c, s in _have('spectre').items()}
NOMODEL = [c for c, d in _dev.items() if d.get('no_model')]
