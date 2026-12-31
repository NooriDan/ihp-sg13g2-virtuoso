"""The settings: config/*.toml says what is ported and checked, the environment (set by the Makefile from config/site.mk) says on what machine.
The scripts hold neither. CONFIG = another folder of settings."""
import os, subprocess, tomllib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def load(name):
    with open(os.path.join(os.environ.get('CONFIG') or ROOT + '/config', name + '.toml'), 'rb') as f: return tomllib.load(f)
KIT = load('kit'); LIB = KIT['library']['name']
def source(checkout, key): return f'{checkout}/{KIT["source"][key]}'
def site(name, default=None):
    v = os.environ.get(name) or default
    if v is None: raise SystemExit(f'{name} is not set: run this through make, which reads config/site.mk')
    return str(v)
def cadence(lines, script):
    """runs csh lines with the Cadence tools on the path"""
    with open(script, 'w') as f: f.write(f'source {site("CADENCE_ENV")}\n' + lines + '\n')
    return subprocess.run([*site('EDA_SH', 'tcsh -f').split(), script]).returncode
