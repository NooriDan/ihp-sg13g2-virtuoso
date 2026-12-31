# Reference generator: runs the ORIGINAL open PyCells in KLayout (klayout -b -r).
#   -rd up=<IHP-Open-PDK>  -rd mode=params -rd out=params.json      dump parameter declarations
#   -rd up=... -rd mode=gds -rd cases=cases.json -rd out=ref.gds    one top cell per case
import sys, os, json
os.environ['KLAYOUT'] = '1'                       # selects the '#ifdef KLAYOUT' branch, as in the GUI
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../gen'))
from conf import KIT, source
py = source(up, 'klayout') + '/python'; TECH = KIT['source']['klayout_technology']; KLIB = KIT['source']['klayout_library']
for p in (py+'/pycell4klayout-api/source/python', py):
    sys.path.insert(0, p)
import pya
if TECH not in pya.Technology.technology_names():
    t = pya.Technology.create_technology(TECH)
    t.load(source(up, 'technology_file'))
import sg13g2_pycell_lib
lib = pya.Library.library_by_name(KLIB, TECH)
L = lib.layout()
if mode == 'params':
    res = {}
    for name in L.pcell_names():
        d = L.pcell_declaration(name)
        res[name] = [dict(name=p.name, type=p.type, default=p.default, desc=p.description,
                          choices=list(p.choice_values()), min=p.min_value, max=p.max_value) for p in d.get_parameters()]
    from cni.tech import Tech
    T = Tech.get(KLIB)
    json.dump(dict(pcells=res, tech=T.getTechParams(), layers=T.stream_layers()), open(out, 'w'), indent=1)
    print(len(res), 'pcells')
else:
    ly = pya.Layout(); ly.dbu = 0.001; ly.technology_name = TECH
    for c in json.load(open(cases)):
        top = ly.create_cell(c['name'])
        pc = L.pcell_declaration(c['cell'])
        # evaluate through produce() directly, so that the Tcl callbacks cannot rewrite parameters
        vals = [c['params'].get(p.name, p.default) for p in pc.get_parameters()]
        pc.produce(ly, [], vals, top)
    o = pya.SaveLayoutOptions(); o.format = 'GDS2'
    ly.write(out, o)
    print('cells', ly.cells())
