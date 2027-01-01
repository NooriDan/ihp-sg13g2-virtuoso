#!/usr/bin/env python3
"""config/ota.toml -> ota_conf.il, which the drawing scripts of make ota read. python3 example/ota_table.py out.il"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../gen'))
from conf import load, table
def pairs(d): return [[k, v] for k, v in d.items()]                # a table that SKILL goes through
def settings():
    c = load('ota'); s, y = c['schematic'], c['symbol']
    s.update(pins=pairs(s['pins']), place=pairs(s['place'])); y['pins'] = pairs(y['pins'])
    c['devices'] = pairs(c['devices']); b = c['bench']
    c['variables'] = [[k, str(b[k])] for k in ('vdd', 'vcm', 'ibias', 'cload')] + [['vstep', str(b['step'])]]; c['corners'] = b['corners']; c['options'] = b['options']; del c['bench'], c['extraction'], c['checks']; return c
if __name__ == '__main__': table(sys.argv[1], 'otConf', settings(), 'example/ota_table.py')
