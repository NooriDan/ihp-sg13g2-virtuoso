"""Calibre for the menu of the library; stands in <library>/calibre with the rules, made by calibre/library.py. Python 3.6 or newer, nothing else.
run.py drc <gds> <cell> <folder> [no_recommended] [antenna] [density] [maximal]     writes <folder>/drc.lyrdb, the report format of KLayout, which the menu shows
run.py lvs <gds> <cell> <folder> <cdl> [any_pins]     writes <folder>/lvs_calibre.rep; the last line on the screen is MATCH or NO MATCH
The command for Calibre is taken from SG13G2_CALIBRE. Exit 0: it ran."""
import os, re, subprocess, sys
from xml.sax.saxutils import escape
HERE = os.path.dirname(os.path.abspath(__file__)); kind, gds, cell, out = sys.argv[1:5]; more = sys.argv[5:]; work = out + '/calibre_' + kind
def run(rules, *options):
    if not os.path.isdir(work): os.makedirs(work)
    with open(work + '/run.svrf', 'w') as f: f.write('LAYOUT PATH "%s"\nLAYOUT PRIMARY "%s"\nLAYOUT SYSTEM GDSII\nPRECISION 1000\n%s' % (gds, cell, rules))
    with open(work + '/log', 'w') as log: return subprocess.call('%s %s run.svrf' % (os.environ.get('SG13G2_CALIBRE', 'calibre'), ' '.join(options)), shell=True, cwd=work, stdout=log, stderr=log, stdin=subprocess.DEVNULL)
def fresh(f):
    if os.path.exists(f): os.remove(f)
    return f
def marks(f):
    """[(rule, text, [(is an edge, points in um)])] of a results file in ASCII"""
    L = open(f, errors='replace').read().split('\n'); unit = float(L[0].split()[1]); i = 1; r = []
    while i < len(L) and L[i].strip():
        name = L[i]; count, _, texts = map(int, L[i + 1].split()[:3]); text = ' '.join(x for x in L[i + 2:i + 2 + texts] if not x.startswith('Rule File ')); i += 2 + texts; shapes = []
        for _ in range(count):
            k, _, n = L[i].split()[:3]; i += 1; left = int(n); p = []
            while left:
                w = L[i].split(); i += 1
                if re.match(r'-?\d+$', w[0]): p += [int(x) / unit for x in w[:4]]; left -= 1
            shapes.append((k == 'e', list(zip(p[::2], p[1::2]))))
        r.append((name, text, shapes))
    return r
if kind == 'drc':
    report = fresh(out + '/drc.lyrdb'); rules = []
    for deck in ['main'] + [m for m in more if m != 'no_recommended']:
        db = fresh(work + '/db_' + deck)
        s = run('LAYOUT INPUT EXCEPTION SEVERITY POLYGON_DEGENERATE 1\nDRC RESULTS DATABASE "db_%s" ASCII\nDRC SUMMARY REPORT "sum_%s"\nDRC MAXIMUM RESULTS 1000\nINCLUDE "%s/drc_%s.svrf"\n' % (deck, deck, HERE, deck), '-drc', '-hier')
        if not os.path.exists(db) or not os.path.getsize(db): print(open(work + '/log').read()[-1500:]); sys.exit(s or 1)
        # IHP's names of recommended rules end with R; the maximal deck has rules of the same names as the main one
        rules += [(n + ' (maximal)' if deck == 'maximal' else n, t, x) for n, t, x in marks(db) if not ('no_recommended' in more and re.search(r'R(_\w+)?$', n))]
    at = lambda p: ';'.join('%.3f,%.3f' % q for q in p)
    with open(report, 'w') as f:
        f.write('<?xml version="1.0" encoding="utf-8"?>\n<report-database>\n <description>Calibre</description>\n <original-file/>\n <generator>calibre/run.py</generator>\n <top-cell>%s</top-cell>\n <tags>\n </tags>\n <categories>\n' % escape(cell))
        for n, t, _ in rules: f.write('  <category>\n   <name>%s</name>\n   <description>%s</description>\n   <categories>\n   </categories>\n  </category>\n' % (escape(n), escape(t)))
        f.write(' </categories>\n <cells>\n  <cell>\n   <name>%s</name>\n   <variant/>\n   <references>\n   </references>\n  </cell>\n </cells>\n <items>\n' % escape(cell))
        for n, _, shapes in rules:
            for edge, p in shapes: f.write("  <item>\n   <tags/>\n   <category>'%s'</category>\n   <cell>%s</cell>\n   <visited>false</visited>\n   <multiplicity>1</multiplicity>\n   <comment/>\n   <image/>\n   <values>\n    <value>%s: (%s)</value>\n   </values>\n  </item>\n" % (escape(n), escape(cell), 'edge' if edge else 'polygon', at(p)))
        f.write(' </items>\n</report-database>\n')
    print('%d marks of %d rules' % (sum(len(s) for *_, s in rules), sum(bool(s) for *_, s in rules)))
else:
    import source
    report = fresh(out + '/lvs_calibre.rep')
    if not os.path.isdir(work): os.makedirs(work)
    with open(work + '/src.spi', 'w') as f: f.write(source.convert(open(more[0]).read()))
    s = run('LAYOUT CASE YES\nSOURCE CASE YES\nSOURCE PATH "src.spi"\nSOURCE PRIMARY "%s"\nSOURCE SYSTEM SPICE\nLVS REPORT "%s"\n%sINCLUDE "%s/lvs.svrf"\n' % (cell, report, 'LVS IGNORE PORTS YES\n' if 'any_pins' in more else '', HERE), '-spice lay.spi', '-lvs', '-hier')
    if not os.path.exists(report): print(open(work + '/log').read()[-1500:]); sys.exit(s or 1)
    print('MATCH' if re.search(r'#\s+CORRECT\s+#', open(report, errors='replace').read()) else 'NO MATCH')
