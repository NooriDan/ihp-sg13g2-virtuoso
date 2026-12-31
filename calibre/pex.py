"""Parasitic extraction with Quantus on the LVS result of Calibre. Used by pex_test.py and example/ota.py.
technology(corner): characterises IHP's stack once (long) ; lvs(): Calibre LVS with the query files Quantus reads ; extract(): one netlist per type"""
import os, re, shutil, subprocess, sys
from calibre import C, HERE, UP, calibre, convert
from conf import site
import source, stack
P = C['pex']; WORK = site('WORK'); TECH = WORK + '/pex'
def quantus(folder, lines, name):
    """runs csh lines with Quantus on the path; the output goes to <name>.log"""
    f = f'{folder}/{name}.csh'
    open(f, 'w').write(f'source {site("CADENCE_ENV")}\nsetenv QRC_HOME {site("QUANTUS_HOME")}\nset path = ($QRC_HOME/bin $path)\ncd {folder}\n' + ''.join(f'{l} >>& {name}.log\n' for l in lines))
    if os.path.exists(f'{folder}/{name}.log'): os.remove(f'{folder}/{name}.log')
    return subprocess.Popen([*site('EDA_SH', 'tcsh -f').split(), f], stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
def technology(corner):
    """the folder with the characterised stack of a corner; made on first use and when the stack changes"""
    d = f'{TECH}/{corner}'; new = stack.ict(f'{UP}/{P["corners"][corner]}'); f = d + '/stack.ict'
    if not (os.path.exists(d + '/qrcTechFile') and open(f).read() == new):
        shutil.rmtree(d, ignore_errors=True); os.makedirs(d); open(f, 'w').write(new)
        quantus(d, [f'Techgen -simulation -multi_cpu {P["threads"]} stack.ict'], 'simulation').wait()
        if not os.path.exists(d + '/qrcTechFile'): raise SystemExit(f'the stack could not be characterised, see {d}/simulation.log')
    return d
QUERY = """gds netprop number 5
gds placeprop number 6
gds devprop number 7
response file query_output/Design.gds.map
gds seed property device original
gds map
response direct
gds write query_output/Design.agf
layout netlist trivial pins YES
layout netlist empty cells YES
layout netlist names NONE
layout netlist primitive device subckts NO
layout netlist hierarchy AGF
layout nametable write query_output/Design.lnn EXPAND_CELLS
layout netlist device templates YES
layout netlist write query_output/Design_pin_xy.spi
source hierarchy write query_output/Design.sph
layout hierarchy write query_output/Design.lph
net xref write query_output/Design.nxf BOX LNXF
instance xref write query_output/Design.ixf
port table write query_output/Design.ports
port table cells write query_output/Design.ports_cells
response file query_output/Design.devtab
device table
response direct
lvs settings report write query_output/Design.lvs_settings
terminate
"""
def contacts(f):
    """the contacts on poly and those on active get a layer each: they differ in resistance, IHP's deck has one layer for both"""
    s = P['split']; t = open(f).read(); a, b = s['poly'], s['active']; new = f'{a} = {s["layer"]} NOT {s["over"]}\n{b} = {s["layer"]} AND {s["over"]}\n'
    t, n = re.subn(rf'(?m)^(CONNECT \S+ )(\S+)( BY ){s["layer"]}$', lambda m: m[1] + m[2] + m[3] + (a if m[2] == s['poly_conductor'] else b), t)
    if n < 2: raise SystemExit(f'{f}: no connections through {s["layer"]}')
    i = t.index('\nCONNECT ') + 1; open(f, 'w').write(t[:i] + new + t[i:])
def lvs(folder, gds, top, cdl, export=True):
    """Calibre LVS of a layout against a CDL netlist; True when they match. export: leaves folder/query_output for the extraction, which can take longer than the LVS"""
    shutil.rmtree(folder, ignore_errors=True); os.makedirs(folder + '/query_output'); convert('lvs', folder + '/rules.svrf'); contacts(folder + '/rules.svrf')
    open(folder + '/src.spi', 'w').write(source.convert(cdl)); open(folder + '/query', 'w').write(QUERY)
    open(folder + '/run.svrf', 'w').write(f'LAYOUT PATH "{gds}"\nLAYOUT PRIMARY "{top}"\nLAYOUT SYSTEM GDSII\nLAYOUT CASE YES\nSOURCE CASE YES\nSOURCE PATH "src.spi"\nSOURCE PRIMARY "{top}"\nSOURCE SYSTEM SPICE\n'
        f'PRECISION 1000\nMASK SVDB DIRECTORY "svdb" QUERY CCI\nLVS REPORT "report"\n{source.statements()}INCLUDE "{folder}/rules.svrf"\n')
    query = f'; calibre -query svdb {top} -query_input query' if export else ''
    calibre(os.path.dirname(folder), {os.path.basename(folder): f"tcsh -fc 'calibre -spice lay.spi -lvs -hier run.svrf{query}'"})
    f = folder + '/query_output/Design.lvs_settings'
    if os.path.exists(f): t = open(f).read(); open(f, 'w').write(re.sub(r'(^# (?!SVDB)[^\n]*:\s*)+\Z', '', t, flags=re.M))      # Calibre 2024.4 ends with headings that have nothing below them; Quantus 23.1 crashes on those
    return bool(re.search(r'#\s+CORRECT\s+#', open(folder + '/report').read()))
def layer_setup():
    s = ''.join(f'pro_layer={k} ext_layer={",".join(v)}\n' for k, v in P['layers'].items())
    return s + ''.join(f'pro_cont={k} ext_cont={v}\n' for k, v in P['contacts'].items())
def schematic_names(text, query):
    """an extracted netlist with layout names, in the names of the schematic: by the tables of Calibre in the folder query (nets: Design.nxf, devices: Design.ixf).
    Quantus can do this too, but version 21.2 stops there. Nets that LVS made no partner for, such as inside a row of resistors, keep their layout name"""
    table = lambda f: [l.split() for l in open(f'{query}/Design.{f}') if l[:1] not in '#%' and len(l.split()) > 3]
    nets, devices, swapped, more, count = {}, {}, set(), {}, {}
    for w in table('nxf'): nets.setdefault(w[1], w[3])
    T = table('ixf'); first = {}
    for w in T:                                                             # several devices compared as one: SS further ones of the schematic, SL of the layout
        if 'SS' in w[4:]: more.setdefault(first[w[1]], []).append(w[3])
        else: first.setdefault(w[1], w[3])
    for w in T:
        if 'SS' in w[4:]: continue
        s = more[w[3]].pop(0) if 'SL' in w[4:] and more.get(w[3]) else w[3]; n = count[s] = count.get(s, -1) + 1; devices[w[1]] = s + (f'@{n}' if n else '')
        if 'X' in w[4:]: swapped.add(w[1])                                  # drawn with source and drain exchanged
    used = set(nets.values())
    def net(n):
        a, b = re.fullmatch(r'(.*?)(#\d+)?', n).groups(); return (nets[a] if a in nets else 'layout_' + a if a in used else a) + (b or '')
    out = []
    for l in re.sub(r'\n\+', ' ', text).split('\n'):
        w = l.split(); k = l[:1].upper()
        if not w or k == '*' or k == '.' and w[0].upper() != '.SUBCKT': out.append(l); continue
        if k == '.': w[2:] = map(net, w[2:])
        elif k in 'RC': w[1:3] = map(net, w[1:3])
        else:
            end = next((i for i, x in enumerate(w) if '=' in x), len(w)) - 1; w[1:end] = map(net, w[1:end]); d = w[0][1:] if w[0][1:] in devices else w[0]
            if d in devices:
                w[0] = devices[d] if devices[d][0].upper() == k else k + devices[d]
                if k == 'M' and d in swapped:
                    w[1], w[3] = w[3], w[1]; v = dict(x.split('=') for x in w[end + 1:])
                    for a, b in (('AD', 'AS'), ('PD', 'PS')):
                        if a in v and b in v: v[a], v[b] = v[b], v[a]
                    w[end + 1:] = [f'{a}={b}' for a, b in v.items()]
        out.append('\n+ '.join(' '.join(w[i:i + 12]) for i in range(0, len(w), 12)))
    return '\n'.join(out)
def extract(folder, top, types, corner='typ', space='schematic', ground=P['ground'], tech=None):
    """{type: netlist file}; types: keys of [pex.types]; space: the names in it, "schematic" or "layout"; ground: the net that takes the capacitance to the substrate"""
    t = f'{folder}/tech_{corner}'; shutil.rmtree(t, ignore_errors=True); shutil.copytree(tech or technology(corner), t, ignore=shutil.ignore_patterns('jobs', '*.log'))
    open(t + '/layer_setup', 'w').write(layer_setup())
    present = {l.split()[0] for l in open(folder + '/query_output/Design.gds.map') if l.strip()}; block = ''.join(f' -blocking {k}:{v}' for k, v in P['block'].items() if k in present)
    quantus(t, [f'Techgen -compilation -lvs_query_directory {folder}/query_output -lvs_run_name Design -layer_setup layer_setup -length_units meters {P["options"]}{block}'], 'compilation').wait(); runs = {}
    if not os.path.exists(t + '/RCXspiceINIT'): raise SystemExit(f'Techgen did not finish, see {t}/compilation.log')
    for k in types:
        o = f'{corner}_{k}'
        open(f'{folder}/{o}.ccl', 'w').write(f'input_db -type calibre -directory_name "{folder}/query_output" -run_name "Design" -layer_map_file "{folder}/query_output/Design.gds.map" -device_property_value 7 -instance_property_value 6 -net_property_value 5\nprocess_technology -technology_directory "{t}"\n'
            f'extract -selection "all" -type "{P["types"][k]}" {P["solver"].get(k, "")}\ncapacitance -ground_net "{ground}" -decoupling_factor 1.0\nfilter_res -remove_dangling_res false\n'
            f'output_db -type spice -include_parasitic_res_model comment -include_parasitic_cap_model comment\n'
            f'output_setup -directory_name "{folder}" -file_name "{o}.spi" -net_name_space "layout" -temporary_directory_name "{o}_tmp"\nlog_file -file_name "{o}_quantus.log"\n')
        runs[k] = quantus(folder, [f'quantus -cmd {o}.ccl'], o)
    for p in runs.values(): p.wait()
    files = {k: f'{folder}/{corner}_{k}.spi' for k in types}
    for k, f in files.items():
        text = open(f).read() if os.path.exists(f) else ''
        if not re.search(r'(?mi)^\.ends', text): raise SystemExit(f'Quantus wrote no netlist, see {folder}/{corner}_{k}.log')
        if space == 'schematic': open(f, 'w').write(schematic_names(text, folder + '/query_output'))
    return files
def magic(folder, gds, top):
    """{(net, net): aF} from Magic with IHP's extraction rules: a second opinion that shares nothing with this flow but the published stack"""
    shutil.rmtree(folder, ignore_errors=True); os.makedirs(folder); rc = f'{UP}/{P["magic"]["rc"]}'
    open(folder + '/run.tcl', 'w').write(f'gds read {gds}\nload {top}\nselect top cell\nextract path .\nextract all\next2spice lvs\next2spice cthresh 0\next2spice -p . -o out.spice\nquit -noprompt\n')
    with open(folder + '/log', 'w') as log: subprocess.run([site('MAGIC', 'magic'), '-dnull', '-noconsole', '-rcfile', rc, 'run.tcl'], cwd=folder, stdin=subprocess.DEVNULL, stdout=log, stderr=log, timeout=C['run']['timeout'])
    return caps(open(folder + '/out.spice').read())
UNIT = dict(f=1e3, p=1e6, a=1.0, n=1e9)
def caps(text):
    """{(net, net): aF} of a SPICE netlist; the nodes of one net (net#1, net:2) are one"""
    net = lambda n: re.split(r'[#:]', n)[0]; cs = {}
    for l in re.sub(r'\n\+', ' ', text).split('\n'):
        w = l.split()
        if l[:1] in ('C', 'c') and len(w) > 3:
            m = re.match(r'([-\d.e+]+)([fpan]?)', w[3], re.I); k = tuple(sorted((net(w[1]), net(w[2])))); cs[k] = cs.get(k, 0) + float(m[1]) * (UNIT[m[2].lower()] if m[2] else 1e18)
    return cs
