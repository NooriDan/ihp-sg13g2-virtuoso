#!/usr/bin/env python3
"""Translate the open IHP SG13G2 PyCells (CNI-style Python) to SKILL++.

Input : the folder `pycells` of config/kit.toml, *.py   (Apache-2.0)
Output: one .ils file. The CNI classes themselves are in runtime/cni.ils, written by hand.
Not translated: defineParamSpecs (parameters come from KLayout's own dump) and via_stack (runtime/viastack.ils)."""
import ast, sys, os, re

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from conf import KIT, source
COMMIT = KIT['source']['commit']
SKIP_FILES = {'via_stack_code'}
SKIP_FUNCS = {'defineParamSpecs', 'get_git_commit_version', 'eng_string_to_float', 'dbCreateVia', 'dbCreateDonut',
              'print', 'LayerGridFix', 'cases', 'case_values', 'dbCreateNet', 'dbCreateTerm'}
RUNTIME_CTORS = {'Box', 'Point', 'PointList', 'Layer', 'Rect', 'Polygon', 'Path', 'Ellipse', 'Text', 'Grouping',
                 'Transform', 'ShapeFilter', 'Numeric', 'ulist'}
BUILTINS = {'len', 'range', 'min', 'max', 'abs', 'int', 'float', 'str', 'round', 'list', 'bool', 'print', 'enumerate',
            'sum', 'getattr', 'eval', 'append', 'fgOr', 'fgAnd', 'fgXor', 'fgNot', 'eng_string_to_float', 'cadr', 'caddr',
            'cadddr', 'Net', 'Pin'}
MATH = {'sqrt', 'sin', 'cos', 'acos', 'asin', 'atan', 'tan', 'log10', 'ceil', 'pi', 'pow', 'degrees', 'radians', 'floor'}
CONST_CLASSES = {
 'Orientation': dict(R0='R0', R90='R90', R180='R180', R270='R270', MY='MY', MYR90='MYR90', MX='MX', MXR90='MXR90'),
 'Location': dict(LOWER_LEFT='lowerLeft', CENTER_LEFT='centerLeft', UPPER_LEFT='upperLeft', LOWER_CENTER='lowerCenter',
                  CENTER_CENTER='centerCenter', UPPER_CENTER='upperCenter', LOWER_RIGHT='lowerRight',
                  CENTER_RIGHT='centerRight', UPPER_RIGHT='upperRight'),
 'Font': dict(EURO_STYLE='roman', ROMAN='roman'), 'PathStyle': dict(TRUNCATE='truncateExtend'),
 'SignalType': dict(SIGNAL='signal'), 'TermType': dict(INPUT_OUTPUT='inputOutput'),
 'Direction': dict(NORTH='n', SOUTH='s', EAST='e', WEST='w'), 'GapStyle': dict(DISTRIBUTE='d'),
 'GuardRingType': dict(NONE='none', NWELL='nwell', PSUB='psub')}

def preprocess(src):
    out, st = [], None
    for l in src.split('\n'):
        if l.startswith('#ifdef'): st = l.split()[1] == 'KLAYOUT'; l = ''
        elif l.startswith('#else') and st is not None: st = not st; l = ''
        elif l.startswith('#endif'): st = None; l = ''
        elif st is False: l = ''
        out.append(l)
    return '\n'.join(out)

class Unsupported(Exception): pass

def q(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n').replace('\t', '\\t') + '"'

def simple(n):
    return isinstance(n, (ast.Name, ast.Constant))

class Tr:
    def __init__(self):
        self.funcs, self.classes, self.gvars, self.sigs = {}, {}, set(), {}
        self.scopes, self.cls, self.tmp, self.where = [], None, 0, ''
        self.warn = []
        self.clsvars = set()

    # ---- names
    def t(self):
        self.tmp += 1
        self.scopes[-1]['locals'].add(f'z{self.tmp}'); return f'z{self.tmp}'
    def name(self, n):
        for s in reversed(self.scopes):
            if n in s['names']: return 'v_' + n
        if n in self.gvars: return 'g_' + n
        if n == 'pi': return '3.141592653589793'
        if n in ('INT_MAX', 'maxsize'): return '1e30'
        if n == 'INT_MIN': return '-1e30'
        if n == 'nil': return '0'
        if self.cls and n in self.clsvars: return f"(pyClsAttr '{self.cls} '{n})"
        # undefined in the original too: Python raises NameError only when the line runs, so do we
        self.warn.append(f'{self.where}: name {n} is undefined in the original')
        return f'(error "%s" "undefined name {n} in the original PyCell")'
    def islocal(self, n): return any(n in s['names'] for s in self.scopes)

    # ---- expressions
    def test(self, e):
        if isinstance(e, ast.Compare): return self.ex(e)
        if isinstance(e, ast.UnaryOp) and isinstance(e.op, ast.Not): return f'(not {self.test(e.operand)})'
        if isinstance(e, ast.BoolOp):
            return '(%s %s)' % ('and' if isinstance(e.op, ast.And) else 'or', ' '.join(map(self.test, e.values)))
        if isinstance(e, ast.Constant) and isinstance(e.value, bool): return 't' if e.value else 'nil'
        return f'(pyT {self.ex(e)})'

    def ex(self, e):
        m = getattr(self, 'x_' + type(e).__name__, None)
        if not m: raise Unsupported(f'{self.where}:{getattr(e, "lineno", 0)}: {type(e).__name__}')
        return m(e)
    def x_Constant(self, e):
        v = e.value
        if v is None or v is False: return 'nil'
        if v is True: return 't'
        if isinstance(v, str): return q(v)
        if isinstance(v, float):
            r = repr(v); return r if ('.' in r or 'e' in r) else r + '.0'
        return repr(v)
    def x_Name(self, e):
        if not self.islocal(e.id) and e.id in self.funcs: return f"'f_{e.id}"
        return self.name(e.id)
    def x_BinOp(self, e):
        a, b = self.ex(e.left), self.ex(e.right)
        op = type(e.op).__name__
        f = dict(Add='pyAdd', Sub='pySub', Mult='pyMul', Div='pyDiv', Mod='pyMod', Pow='pyPow', FloorDiv='pyFDiv', BitAnd='band')[op]
        return f'({f} {a} {b})'
    def x_UnaryOp(self, e):
        if isinstance(e.op, ast.Not): return f'(not {self.test(e.operand)})'
        if isinstance(e.op, ast.USub):
            if isinstance(e.operand, ast.Constant): return '-' + self.ex(e.operand)
            return f'(minus {self.ex(e.operand)})'
        return self.ex(e.operand)
    def x_BoolOp(self, e):
        vals = [self.ex(v) for v in e.values]
        r = vals[-1]
        for v in reversed(vals[:-1]):
            t = self.t()
            r = f'(if (pyT (setq {t} {v})) {t} {r})' if isinstance(e.op, ast.Or) else f'(if (pyT (setq {t} {v})) {r} {t})'
        return r
    def x_IfExp(self, e): return f'(if {self.test(e.test)} {self.ex(e.body)} {self.ex(e.orelse)})'
    def typename(self, n):
        return {'ast': 0}.get(n) or ast.unparse(n).split('.')[-1]
    def x_Compare(self, e):
        parts, left = [], e.left
        for op, right in zip(e.ops, e.comparators):
            o = type(op).__name__
            if isinstance(left, ast.Call) and isinstance(left.func, ast.Name) and left.func.id == 'type':
                r = f"(pyIsType {self.ex(left.args[0])} '{self.typename(right)})"
                if o in ('NotEq', 'IsNot'): r = f'(not {r})'
            elif isinstance(right, ast.Constant) and right.value is None:
                r = f'(null {self.ex(left)})'
                if o in ('NotEq', 'IsNot'): r = f'(not {r})'
            else:
                a, b = self.ex(left), self.ex(right)
                r = {'Eq': f'(pyEq {a} {b})', 'NotEq': f'(not (pyEq {a} {b}))', 'Is': f'(pyEq {a} {b})',
                     'IsNot': f'(not (pyEq {a} {b}))', 'Lt': f'(lessp {a} {b})', 'Gt': f'(greaterp {a} {b})',
                     'LtE': f'(leqp {a} {b})', 'GtE': f'(geqp {a} {b})', 'In': f'(pyIn {a} {b})',
                     'NotIn': f'(not (pyIn {a} {b}))'}[o]
            parts.append(r); left = right
        return parts[0] if len(parts) == 1 else '(and %s)' % ' '.join(parts)
    def x_List(self, e): return '(pyList %s)' % ' '.join(map(self.ex, e.elts)) if len(e.elts) < 200 else \
        '(pyMk (nconc %s))' % ' '.join('(list %s)' % ' '.join(map(self.ex, e.elts[i:i+100])) for i in range(0, len(e.elts), 100))
    x_Tuple = x_List
    def x_Dict(self, e):
        return '(pyDict %s)' % ' '.join(f'(list {self.ex(k)} {self.ex(v)})' for k, v in zip(e.keys, e.values))
    def x_Subscript(self, e):
        o = self.ex(e.value)
        if isinstance(e.slice, ast.Slice):
            if e.slice.step: raise Unsupported(f'{self.where}: slice step')
            return '(pySlice %s %s %s)' % (o, self.ex(e.slice.lower) if e.slice.lower else 0,
                                          self.ex(e.slice.upper) if e.slice.upper else 'nil')
        return f'(pyIx {o} {self.ex(e.slice)})'
    def x_Attribute(self, e):
        if isinstance(e.value, ast.Name) and not self.islocal(e.value.id):
            b = e.value.id
            if b == 'Font': return '"roman"'
            if b in CONST_CLASSES: return q(CONST_CLASSES[b][e.attr])
            if b == 'math': return self.name(e.attr)
            if b == 'sys': return '1e30'
            if b in self.classes: return f"(pyClsAttr '{b} '{e.attr})"
        if e.attr == '__name__' and isinstance(e.value, ast.Attribute) and e.value.attr == '__class__':
            return f'(pyClassName {self.ex(e.value.value)})'
        return f"(pyA {self.ex(e.value)} '{e.attr})"
    def x_JoinedStr(self, e):
        out = []
        for v in e.values:
            out.append(q(v.value) if isinstance(v, ast.Constant) else
                       '(pyFmt1 %s %s)' % (self.ex(v.value), q(v.format_spec.values[0].value) if v.format_spec else '""'))
        return '(pyCat %s)' % ' '.join(out)
    def comp(self, e, elt):
        g = e.generators
        s = {'names': set(), 'locals': set()}; 
        self.scopes.append(s); self.tmp += 1; acc = f'a{self.tmp}'
        its = []
        for c in g:
            it = self.ex(c.iter)
            names = [x.id for x in ast.walk(c.target) if isinstance(x, ast.Name)]
            s['names'].update(names)
            its.append((c, it, names))
        body = f'(setq {acc} (cons {elt()} {acc}))'
        for c, it, names in reversed(its):
            for i in c.ifs: body = f'(when {self.test(i)} {body})'
            self.tmp += 1; iv = f'i{self.tmp}'
            if isinstance(c.target, ast.Name): b = f'(let ((v_{names[0]} {iv})) {body})'
            else: b = '(let (%s) %s)' % (' '.join(f'(v_{x.id} (pyIx {iv} {k}))' for k, x in enumerate(c.target.elts)), body)
            body = f'(foreach {iv} (pyIter {it}) {b})'
        self.scopes.pop()
        loc = ' '.join(sorted(s['locals']))
        return f'(let (({acc} nil) {loc}) {body} (reverse {acc}))'
    def x_ListComp(self, e): return '(pyMk %s)' % self.comp(e, lambda: self.ex(e.elt))
    x_GeneratorExp = x_ListComp
    def x_DictComp(self, e): return "(apply 'pyDict %s)" % self.comp(e, lambda: f'(list {self.ex(e.key)} {self.ex(e.value)})')

    def args(self, c, sig=None):
        """positional argument list; keywords are placed by the callee's signature"""
        a = [self.ex(x) for x in c.args]
        if c.keywords:
            if sig is None: raise Unsupported(f'{self.where}:{c.lineno}: keywords for unknown callee {ast.unparse(c.func)}')
            names, defaults = sig
            d = {k.arg: self.ex(k.value) for k in c.keywords}
            rest = names[len(a):]
            while rest and rest[-1] not in d: rest = rest[:-1]
            for n in rest: a.append(d[n] if n in d else self.ex(defaults[n]))
        return a
    def x_Call(self, c):
        f = c.func
        if isinstance(f, ast.Subscript): f = f.value            # ulist[Rect]()
        if isinstance(f, ast.Name):
            n = f.id
            if n in ('type',): raise Unsupported(f'{self.where}:{c.lineno}: bare type()')
            if n == 'isinstance':
                ts = c.args[1].elts if isinstance(c.args[1], ast.Tuple) else [c.args[1]]
                return '(or %s)' % ' '.join(f"(pyIsType {self.ex(c.args[0])} '{self.typename(t)})" for t in ts)
            if self.islocal(n):
                return '(funcall v_%s %s)' % (n, ' '.join(self.args(c, self.localsig(n))))
            if n in self.funcs: return '(f_%s %s)' % (n, ' '.join(self.args(c, self.sigs[n])))
            if n in self.classes: return "(pyNew '%s %s)" % (n, ' '.join(self.args(c, self.sigs.get('class ' + n))))
            if n == 'get_git_commit_version': return q(COMMIT)
            if n in CONST_CLASSES: return self.ex(c.args[0])
            if n in RUNTIME_CTORS or n in BUILTINS or n in MATH: return '(py_%s %s)' % (n, ' '.join(self.args(c)))
            raise Unsupported(f'{self.where}:{c.lineno}: call {n}')
        if isinstance(f, ast.Attribute):
            v = f.value
            if ast.unparse(f) == 'GuardRingType.cases': return '(pyList "none" "nwell" "psub")'
            if isinstance(v, ast.Name) and not self.islocal(v.id):
                if v.id == 'math': return '(py_%s %s)' % (f.attr, ' '.join(self.args(c)))
                if v.id in RUNTIME_CTORS: return '(pyS_%s_%s %s)' % (v.id, f.attr, ' '.join(self.args(c)))
            if isinstance(v, ast.Call) and isinstance(v.func, ast.Name) and v.func.id == 'super':
                base = self.classes[self.cls]['base']
                return "(pySuper '%s '%s v_%s %s)" % (base, f.attr, self.scopes[0]['self'], ' '.join(self.args(c)))
            if f.attr == 'format' and isinstance(v, ast.Constant):
                return '(pyFormat %s %s)' % (q(v.value), ' '.join(self.args(c)))
            return "(pyCall %s '%s %s)" % (self.ex(v), f.attr, ' '.join(self.args(c, self.sigs.get('method ' + f.attr))))
        raise Unsupported(f'{self.where}:{c.lineno}: call form')
    def localsig(self, n):
        for s in reversed(self.scopes):
            if n in s.get('sigs', {}): return s['sigs'][n]

    # ---- statements
    def assign(self, tgt, val):
        if isinstance(tgt, ast.Name):
            return f'(setq {self.name(tgt.id)} {val})'
        if isinstance(tgt, ast.Attribute): return f"(pySetA {self.ex(tgt.value)} '{tgt.attr} {val})"
        if isinstance(tgt, ast.Subscript): return f'(pySetIx {self.ex(tgt.value)} {self.ex(tgt.slice)} {val})'
        if isinstance(tgt, (ast.Tuple, ast.List)):
            t = self.t()
            return f'(setq {t} {val}) ' + ' '.join(self.assign(x, f'(pyIx {t} {i})') for i, x in enumerate(tgt.elts))
        raise Unsupported(f'{self.where}: assign target')
    def body(self, stmts, ind):
        out = []
        for s in stmts:
            r = self.st(s, ind)
            if r: out.append('  ' * ind + r)
        return '\n'.join(out) or '  ' * ind + 'nil'
    def st(self, s, ind):
        k = type(s).__name__
        if k == 'Expr':
            if isinstance(s.value, ast.Constant): return ''
            return self.ex(s.value)
        if k == 'Assign':
            if len(s.targets) == 1: return self.assign(s.targets[0], self.ex(s.value))
            t = self.t(); return f'(setq {t} {self.ex(s.value)}) ' + ' '.join(self.assign(x, t) for x in s.targets)
        if k == 'AnnAssign': return self.assign(s.target, self.ex(s.value)) if s.value else ''
        if k == 'AugAssign':
            f = dict(Add='pyIAdd', Sub='pySub', Mult='pyMul', Div='pyDiv')[type(s.op).__name__]
            return self.assign(s.target, f'({f} {self.ex(s.target)} {self.ex(s.value)})')
        if k == 'Return': return f'(return {self.ex(s.value) if s.value else "nil"})'
        if k in ('Pass', 'Import', 'ImportFrom', 'Global'): return ''
        if k == 'Raise': return '(error "%%s" %s)' % (self.ex(s.exc.args[0]) if isinstance(s.exc, ast.Call) and s.exc.args else '"PyCell error"')
        if k == 'If':
            p = '  ' * ind
            r = f'(if {self.test(s.test)} (progn\n{self.body(s.body, ind+1)})'
            if s.orelse: r += f'\n{p} (progn\n{self.body(s.orelse, ind+1)})'
            return r + ')'
        if k == 'Match':
            subj = self.t(); r = '(cond'
            for c in s.cases:
                cond = f'(pyEq {subj} {self.ex(c.pattern.value)})' if isinstance(c.pattern, ast.MatchValue) else 't'
                r += f'\n({cond}\n{self.body(c.body, ind+1)})'
            return f'(setq {subj} {self.ex(s.subject)}) ' + r + ')'
        if k in ('For', 'While'):
            own = self.jumps(s.body)
            b = self.body(s.body, ind + 1)
            if 'Continue' in own: b = f"(catch 'pyCont (progn\n{b}))"
            if k == 'For':
                self.tmp += 1; iv = f'i{self.tmp}'
                r = f'(foreach {iv} (pyIter {self.ex(s.iter)}) {self.assign(s.target, iv)}\n{b})'
            else: r = f'(while {self.test(s.test)}\n{b})'
            if 'Break' in own: r = f"(catch 'pyBrk {r})"
            if s.orelse: raise Unsupported(f'{self.where}: loop else')
            return r
        if k == 'Continue': return "(throw 'pyCont t)"
        if k == 'Break': return "(throw 'pyBrk t)"
        if k == 'FunctionDef':
            self.scopes[-1].setdefault('sigs', {})[s.name] = self.sig(s)
            return f'(setq v_{s.name} {self.lam(s)})'
        raise Unsupported(f'{self.where}:{s.lineno}: statement {k}')
    def jumps(self, stmts):
        r = set()
        def w(n):
            if isinstance(n, (ast.For, ast.While, ast.FunctionDef)): return
            if isinstance(n, (ast.Break, ast.Continue)): r.add(type(n).__name__)
            for c in ast.iter_child_nodes(n): w(c)
        for s in stmts: w(s)
        return r
    def sig(self, f, drop=0):
        a = [x.arg for x in f.args.args]; d = f.args.defaults
        return a[drop:], dict(zip(a[len(a)-len(d):], d))
    def localnames(self, f):
        n, gl = set(), set()
        def w(x):
            if isinstance(x, ast.Global): gl.update(x.names)
            if isinstance(x, (ast.ListComp, ast.GeneratorExp, ast.DictComp)): return
            if isinstance(x, ast.FunctionDef): n.add(x.name); return
            if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store): n.add(x.id)
            for c in ast.iter_child_nodes(x): w(c)
        for s in f.body: w(s)
        return n - gl
    def lam(self, f, head='(lambda (%s)', extra_self=False):
        a = [x.arg for x in f.args.args]; d = f.args.defaults; nd = len(a) - len(d)
        ps = [f'v_{x}' for x in a[:nd]]
        if d: ps.append('@optional ' + ' '.join(f'(v_{x} {self.ex(v) if not (isinstance(v, ast.Attribute)) else self.ex(v)})' for x, v in zip(a[nd:], d)))
        if f.args.vararg: ps.append('@rest r_' + f.args.vararg.arg)
        if extra_self: ps.insert(0, 'v__static')
        loc = self.localnames(f) - set(a)
        names = set(a) | loc | ({f.args.vararg.arg} if f.args.vararg else set())
        s = {'names': names, 'locals': set(), 'self': a[0] if a else None}
        self.scopes.append(s)
        b = self.body(f.body, 2)
        self.scopes.pop()
        lv = sorted('v_' + x for x in loc) + sorted(s['locals'])
        if f.args.vararg:
            v = f.args.vararg.arg
            b = f'    (setq v_{v} (pyMk r_{v}))\n' + b; lv.append('v_' + v)
        return head % ' '.join(ps) + f'\n  (prog ({" ".join(lv)})\n{b}))'

    # ---- modules
    def collect(self, mod, tree):
        for n in tree.body:
            if isinstance(n, ast.FunctionDef) and n.name not in SKIP_FUNCS:
                self.funcs[n.name] = n; self.sigs[n.name] = self.sig(n)       # last definition wins, as in Python
            if isinstance(n, ast.ClassDef) and n.name not in CONST_CLASSES and n.name != 'StrEnum':
                self.classes[n.name] = dict(node=n, base=ast.unparse(n.bases[0]) if n.bases else 'object', mod=mod)
                for m in n.body:
                    if isinstance(m, ast.FunctionDef): 
                        st = any(ast.unparse(x) == 'staticmethod' for x in m.decorator_list)
                        self.sigs.setdefault('method ' + m.name, self.sig(m, 0 if st else 1))
                flds = [m.target.id for m in n.body if isinstance(m, ast.AnnAssign)]
                if any('dataclass' in ast.unparse(x) for x in n.decorator_list):
                    self.classes[n.name]['fields'] = flds; self.sigs['class ' + n.name] = (flds, {})
            if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and not n.targets[0].id.startswith('__') \
               and n.targets[0].id not in ('nil', 'tech'): self.gvars.add(n.targets[0].id)

    def emit(self, mod, tree):
        out = [f'\n;;; ---- translated from {mod}.py']
        for n in tree.body:
            self.where = f'{mod}.{getattr(n, "name", "")}'
            if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and n.targets[0].id in self.gvars:
                self.scopes = [{'names': set(), 'locals': set()}]
                if n.targets[0].id == 'techparams': out.append('(setq g_techparams pyTechParams)')
                elif n.targets[0].id == 'SG13_TECHNOLOGY': out.append('(setq g_SG13_TECHNOLOGY "SG13_dev")')
                elif n.targets[0].id == 'SG13_GRID': out.append("(setq g_SG13_GRID (pyIx pyTechParams \"grid\"))   ; getGridResolution() is 0.0 in the original, which then takes 0.005")
                else: out.append(self.assign(n.targets[0], self.ex(n.value)))
            elif isinstance(n, ast.FunctionDef) and self.funcs.get(n.name) is n:
                self.scopes = []; self.cls = None
                out.append(self.lam(n, f'(defun f_{n.name} (%s)'))
            elif isinstance(n, ast.ClassDef) and n.name in self.classes:
                c = self.classes[n.name]; self.cls = n.name
                self.clsvars = {m.targets[0].id for m in n.body if isinstance(m, ast.Assign)}
                out.append("(pyClass '%s '%s '(%s))" % (n.name, c['base'], ' '.join(c.get('fields', []))))
                for m in n.body:
                    if isinstance(m, ast.FunctionDef) and m.name not in SKIP_FUNCS:
                        self.scopes = []; self.where = f'{mod}.{n.name}.{m.name}'
                        st = any(ast.unparse(x) == 'staticmethod' for x in m.decorator_list)
                        out.append(self.lam(m, f'(defun m_{n.name}_{m.name} (%s)', st))
                    if isinstance(m, ast.Assign):
                        self.scopes = [{'names': set(), 'locals': set()}]
                        out.append(f"(pySetClsAttr '{n.name} '{m.targets[0].id} {self.ex(m.value)})")
        return '\n'.join(out)

ORDER = ['utility_functions', 'geometry', 'thermal', 'guard_ring_code', 'device_base_code', 'res_base_code',
         'rfmosfet_base_code', 'inductors_code']

def main(up, out):
    d = source(up, 'pycells')
    mods = ORDER + sorted(f[:-3] for f in os.listdir(d) if f.endswith('_code.py') and f[:-3] not in ORDER)
    tr, trees = Tr(), {}
    for m in mods:
        if m in SKIP_FILES: continue
        trees[m] = ast.parse(preprocess(open(f'{d}/{m}.py', encoding='utf-8').read()))
        tr.collect(m, trees[m])
    text, bad = [], []
    for m, t in trees.items():
        try: text.append(tr.emit(m, t))
        except Unsupported as e: bad.append(str(e))
    open(out, 'w').write(
        ';;; GENERATED by gen/py2skill.py from the IHP Open PDK PyCells. Do not edit.\n'
        ';;; Copyright 2023-2025 IHP PDK Authors, Apache License 2.0; translated to SKILL++.\n' + '\n'.join(text) + '\n')
    for b in bad: print('UNSUPPORTED', b)
    for b in tr.warn: print('note:', b)
    print(len(trees), 'modules,', len(tr.funcs), 'functions,', len(tr.classes), 'classes,', len(bad), 'failed')
    return 1 if bad else 0

if __name__ == '__main__': sys.exit(main(*sys.argv[1:3]))
