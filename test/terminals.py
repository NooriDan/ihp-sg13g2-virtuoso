# klayout -b -r terminals.py -rd dir=<run/build/lvs> -rd out=terminals.json
# From KLayout's LVS databases of the _pins cells: for every matched device, terminal by terminal, the net name in the layout
# (a label with the terminal's name) against the net name in the schematic netlist (<case>_T_<terminal>).
import pya, glob, json, os
res = {}
for f in sorted(glob.glob(dir + '/*__0_pins.lvsdb')):
    c = os.path.basename(f)[:-len('__0_pins.lvsdb')]; db = pya.LayoutVsSchematic(); db.read(f); x = db.xref(); rows = []
    for cp in x.each_circuit_pair():
        for dp in x.each_device_pair(cp):
            a, b = dp.first(), dp.second()
            if a is None or b is None: rows.append(('unpaired', '', '')); continue
            for td in b.device_class().terminal_definitions():
                n, m = a.net_for_terminal(td.id()), b.net_for_terminal(td.id())
                rows.append((td.name, n.expanded_name() if n else '-', m.expanded_name() if m else '-'))
    ok = bool(rows); named = 0; swap = {frozenset('DS'), frozenset(('PLUS', 'MINUS')), frozenset(('LA', 'LB'))}
    for t, n, m in rows:
        if t == 'unpaired': ok = False; continue
        m = m.upper().split('_T_')[-1]; names = n.upper().split(',')
        if n.startswith('$') or n == '-': continue
        named += 1          # 'VDD,VSS': the label hit two metals; one of the names must fit
        if m not in names and not any(frozenset((q, m)) in swap for q in names): ok = False
    res[c] = ['ok' if ok and named else 'no name' if ok else 'WRONG', named, len(rows), rows]
json.dump({k: v[0] for k, v in res.items()}, open(out, 'w'), indent=1)
for k, v in res.items(): print(k, v[0], f'{v[1]} of {v[2]} terminals named', ' '.join(f'{t}:{n}={m.split("_T_")[-1]}' for t, n, m in v[3]))
print('terminals right:', sum(v[0] == 'ok' for v in res.values()), 'of', len(res))
