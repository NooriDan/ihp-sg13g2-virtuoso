"""IHP's published layer stack (an ITF file) as the process description of Quantus Techgen (an ICT file). Every number comes from the ITF.
python3 calibre/stack.py in.itf out.ict"""
import re, sys
def read(path):
    """the layers of an ITF from the bottom up with their heights, and the vias; heights in um above the silicon outside the active area"""
    t = re.sub(r'(?m)^\$.*$', '', open(path).read()); out = []; vias = []
    for kind, name, body in re.findall(r'(DIELECTRIC|CONDUCTOR|VIA)\s+(\w+)\s*\{([^}]*)\}', t):
        v = {k: x if re.search('[A-Za-z]', x) else float(x) for k, x in re.findall(r'(\w+)\s*=\s*(\S+)', body)}
        (vias if kind == 'VIA' else out).append((kind, name, v))
    z = 0.0; layers = []                       # an ITF conductor lies inside the dielectric listed above it: it does not add to the height
    for kind, name, v in reversed(out):
        layers.append((kind, name, z, v))
        if kind == 'DIELECTRIC': z += v['THICKNESS']
    return layers, vias
def ict(path):
    layers, vias = read(path); low = next(z for k, n, z, v in layers if v.get('LAYER_TYPE') == 'DIFFUSION'); s = 'process "sg13g2" {\n  background_dielectric_constant 1.0\n}\nwell nwell {}\nwell pwell {}\n'
    for k, n, z, v in layers:
        if v.get('LAYER_TYPE') == 'DIFFUSION':
            for d in ('n', 'p'): s += f'diffusion "{n}_{d}" {{\n  thickness {v["THICKNESS"]:g}\n  resistivity {v["RPSQ"]:g}\n}}\n'
    for k, n, z, v in layers:
        if k == 'CONDUCTOR' and v.get('LAYER_TYPE') != 'DIFFUSION':
            s += (f'conductor "{n}" {{\n  min_spacing {v["SMIN"]:g}\n  min_width {v["WMIN"]:g}\n  height {z - low:.4g}\n  thickness {v["THICKNESS"]:g}\n'
                  f'  resistivity {v["RPSQ"]:g}\n  gate_forming_layer {"true" if v.get("LAYER_TYPE") == "GATE" else "false"}\n}}\n')
    for k, n, z, v in layers:
        if k == 'DIELECTRIC' and z >= low - 1e-9:
            s += f'dielectric "{n}" {{\n  conformal FALSE\n  height {z - low:.4g}\n  thickness {v["THICKNESS"]:g}\n  dielectric_constant {v["ER"]:g}\n}}\n'
    active = next(n for k, n, z, v in layers if v.get('LAYER_TYPE') == 'DIFFUSION')
    for k, n, v in vias:
        for b in ([f'{active}_n', f'{active}_p'] if v['FROM'] == active else [v['FROM']]):
            s += f'via "{n}{b[-2:] if v["FROM"] == active else ""}" {{\n  top_layer {v["TO"]}\n  bottom_layer {b}\n  contact_resistance {v["RPV"]:g}\n}}\n'
    return s
if __name__ == '__main__': open(sys.argv[2], 'w').write(ict(sys.argv[1]))
