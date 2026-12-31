#!/usr/bin/env python3
"""osdi.py <IHP checkout> <out>: IHP's Verilog-A for ngspice, compiled with OpenVAF (needed for the comparison only)."""
import os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from conf import load, site, source
up, out = sys.argv[1:3]; os.makedirs(out, exist_ok=True); names = load('device_cases')['run']['osdi']; va = source(up, 'veriloga')
for n in names:
    f = subprocess.run(['find', '-L', va, '-name', n + '.va'], capture_output=True, text=True).stdout.split()
    if len(f) != 1: sys.exit(f'{n}.va: found {f}')
    subprocess.run([site('OPENVAF', 'openvaf-r'), f[0], '-o', f'{out}/{n}.osdi'], check=True)
print(len(names), 'models compiled')
