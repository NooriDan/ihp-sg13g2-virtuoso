; The numbers and the geometry of the PCell runtime, function by function, against values worked out by hand. No library is needed.
load(strcat(getShellEnvVar("SG_PORT") "/runtime/cni.ils"))
let((log (bad 0) (n 0) L P C S)
  log = outfile("./geometry.txt")
  procedure(check(name ok) n = n+1  unless(ok bad = bad+1)  fprintf(log "%s  %s\n" if(ok "PASS" "FAIL") name))
  procedure(near(a b) floatp(a) && abs(a-b) <= 1e-12*abs(b))
  procedure(xy(o) mapcar(lambda((p) list(get(p 'x) get(p 'y))) if(pyCls(o) get(o 'v) o)))                  ; ((x y) ...)
  procedure(pts(l) py_PointList(pyMk(mapcar(lambda((p) py_Point(car(p) cadr(p))) l))))
  procedure(pairs(a b) mapcar(lambda((p q) list(p q)) a b))
  procedure(same(o l) length(xy(o)) == length(l) && forall(k pairs(xy(o) l) abs(caar(k)-caadr(k)) < 1e-9 && abs(cadar(k)-cadadr(k)) < 1e-9))
  procedure(squeeze(l) pyCall(pts(l) 'compress))
  procedure(message(v) let((r) r = errset(py_Numeric(v)) if(r "" sprintf(nil "%L" errset.errset))))         ; text of the error, "" when there is none
  procedure(line(a b c) pyCollinear(py_Point(car(a) cadr(a)) py_Point(car(b) cadr(b)) py_Point(car(c) cadr(c))))

  ; numbers with SI letters
  foreach(k '((3 3.0) (-2.5 -2.5) ("0.35u" 0.35e-6) ("7" 7.0) ("-1.5n" -1.5e-9) ("+2k" 2e3) (".5" 0.5) ("-.5u" -0.5e-6) ("5." 5.0) ("5.u" 5e-6) ("0" 0.0)
              ("010" 10.0) ("1e3" 1e3) ("1E3" 1e3) ("1e-3" 1e-3) ("2.5E+2" 250.0) ("1e-3k" 1.0) ("1e08" 1e8) ("1E" 1e18) ("3EE" 3e18) ("4e" 4.0) ("4e-" 4.0) ("0x10" 0.0)
              ("50%" 0.5) ("0.13um" 0.13e-6) ("5q" 5.0) ("5 u" 5.0) ("1.2.3" 1.2) ("12345.678901" 12345.678901))
    check(sprintf(nil "py_Numeric %L" car(k)) near(py_Numeric(car(k)) cadr(k))))
  foreach(k '("u" "abc" "-" "." "-.u" "e3" " 5") check(sprintf(nil "py_Numeric %L is an error that names it" k) nindex(message(k) k)))
  check("py_Numeric of an empty text is an error" message("") != "")
  check("py_Numeric nil is an error" message(nil) != "")
  S = inScheme(pyScale)                 ; a variable of the SKILL++ files
  L = '(("y" -24) ("z" -21) ("a" -18) ("f" -15) ("p" -12) ("n" -9) ("u" -6) ("m" -3) ("c" -2) ("%" -2) ("k" 3) ("K" 3) ("M" 6) ("G" 9) ("T" 12) ("P" 15) ("E" 18) ("Z" 21) ("Y" 24))
  check("pyScale has the 19 letters" length(S) == 19)
  foreach(k L check(strcat("pyScale " car(k)) near(cadr(assoc(car(k) S)) 10.0**cadr(k)) && near(py_Numeric(strcat("2" car(k))) 2*10.0**cadr(k))))

  ; three points on a line
  check("pyCollinear horizontal" line('(0 0.1) '(0.3 0.1) '(0.7 0.1)))
  check("pyCollinear vertical" line('(0.1 5) '(0.1 -3) '(0.1 0.7)))
  check("pyCollinear diagonal" line('(0 0) '(1 2) '(3 6)))
  check("pyCollinear middle point outside" line('(0 0) '(5 5) '(2 2)))
  check("pyCollinear two equal points" line('(0.3 0.7) '(0.3 0.7) '(1 2)) && line('(1 2) '(0.3 0.7) '(0.3 0.7)) && line('(1 2) '(0.3 0.7) '(1 2)))
  check("pyCollinear three equal points" line('(0.3 0.7) '(0.3 0.7) '(0.3 0.7)))
  check("pyCollinear corner is nil" line('(0 0) '(1 0) '(1 1)) == nil)
  check("pyCollinear has no tolerance" line('(0 0) '(1 1e-9) '(2 0)) == nil)

  ; superfluous points
  P = pts('((0 0) (1 0) (2 0) (2 1) (2 2) (0 2)))
  C = pyCall(P 'compress)
  check("compress drops points on a line" same(C '((0 0) (2 0) (2 2) (0 2))))
  check("compress returns a new point list" pyCls(C) == 'PointList && length(get(P 'v)) == 6)
  check("compress merges equal neighbours" same(squeeze('((0 0) (0 0) (1 0) (1 0) (1 0) (1 1) (1 1))) '((0 0) (1 0) (1 1))))
  check("compress repeated point on a line" same(squeeze('((0 0) (1 0) (1 0) (2 0) (3 1))) '((0 0) (2 0) (3 1))))
  check("compress a straight line" same(squeeze('((0 0) (1 1) (2 2) (3 3) (4 4))) '((0 0) (4 4))))
  check("compress keeps corners" same(squeeze('((0 0) (1 0) (1 1) (2 1))) '((0 0) (1 0) (1 1) (2 1))))
  check("compress keeps first and last on the closing line" same(squeeze('((1 0) (2 0) (2 2) (0 2) (0 0))) '((1 0) (2 0) (2 2) (0 2) (0 0))))
  check("compress drops the tip of a spike" same(squeeze('((0 0) (5 0) (2 0) (2 2))) '((0 0) (2 0) (2 2))))
  check("compress way out and back" same(squeeze('((0 0) (1 0) (1 1) (1 0) (2 1))) '((0 0) (1 0) (2 1))))
  check("compress closed list gives its first point" same(squeeze('((1 2) (4 2) (4 5) (1 2))) '((1 2))))
  check("compress three equal points" same(squeeze('((1 2) (1 2) (1 2))) '((1 2))))
  foreach(l '(nil ((1 2)) ((1 2) (3 4)) ((1 2) (1 2))) P = pts(l) check(sprintf(nil "compress %L as it is" l) eq(pyCall(P 'compress) P)))
  check("compress ignores close" same(pyCall(pts('((0 0) (1 0) (2 0) (2 1))) 'compress nil) '((0 0) (2 0) (2 1))) && same(pyCall(pts('((0 0) (1 0) (2 0) (2 1))) 'compress t) '((0 0) (2 0) (2 1))))
  check("compress of a plain list" same(pyCall(pyList(py_Point(0 0) py_Point(1 0) py_Point(2 0) py_Point(2 1)) 'compress) '((0 0) (2 0) (2 1))))

  ; inside a polygon: a U with a slot from above, a triangle, a star that crosses itself
  P = pts('((0 0) (6 0) (6 4) (4 4) (4 2) (2 2) (2 4) (0 4)))
  foreach(k '((1 1 t) (3 1 t) (1 3 t) (5 3 t) (3 3 nil) (7 1 nil) (-1 1 nil) (3 5 nil) (3 -1 nil) (1 2 t) (5 2 t) (-1 2 nil) (7 2 nil) (-1 4 nil) (-1 0 nil))
    check(sprintf(nil "containsPoint U %L" list(car(k) cadr(k))) pyCall(P 'containsPoint py_Point(car(k) cadr(k))) == caddr(k)))
  foreach(k '((0 0) (3 0) (6 2) (4 3) (3 2) (6 4) (0 4))
    check(sprintf(nil "containsPoint U border %L ends without error" k) errset(pyCall(P 'containsPoint py_Point(car(k) cadr(k))))))
  C = pts('((0 0) (4 0) (4 4) (0 4)))            ; the vias of a filled bondpad depend on this
  check("containsPoint right and top edge are inside" pyCall(C 'containsPoint py_Point(4 2)) && pyCall(C 'containsPoint py_Point(2 4)) && pyCall(C 'containsPoint py_Point(4 4)))
  check("containsPoint left and bottom edge are outside" !pyCall(C 'containsPoint py_Point(0 2)) && !pyCall(C 'containsPoint py_Point(2 0)) && !pyCall(C 'containsPoint py_Point(0 0)))
  P = pts('((0 0) (4 2) (0 4)))                  ; the ray through the tip must count it right
  check("containsPoint triangle" pyCall(P 'containsPoint py_Point(1 2)) && pyCall(P 'containsPoint py_Point(1 1)) && !pyCall(P 'containsPoint py_Point(-1 2)) && !pyCall(P 'containsPoint py_Point(3 1)))
  P = pts('((0 3) (2 -3) (-3 1) (3 1) (-2 -3)))
  check("containsPoint star: middle is outside, arm inside" !pyCall(P 'containsPoint py_Point(0 0)) && pyCall(P 'containsPoint py_Point(0 2)))
  check("containsPoint closed list" pyCall(pts('((0 0) (2 0) (2 2) (0 2) (0 0))) 'containsPoint py_Point(1 1)))
  check("containsPoint of nothing and of one point" !pyCall(pts(nil) 'containsPoint py_Point(0 0)) && !pyCall(pts('((1 1))) 'containsPoint py_Point(1 1)))

  ; ellipse
  C = py_Box(1 2 5 4)
  check("pyEllPts 4 points" same(pyEllPts(C 4) '((1 3) (3 4) (5 3) (3 2))))
  P = pyEllPts(C 64)
  check("pyEllPts 64 points, plain list" length(P) == 64 && pyCls(car(P)) == 'Point)
  check("pyEllPts quarters" same(list(nth(0 P) nth(16 P) nth(32 P) nth(48 P)) '((1 3) (3 4) (5 3) (3 2))))
  check("pyEllPts 45 degrees" same(list(nth(8 P)) list(list(3-sqrt(2.0) 3+sqrt(0.5)))))
  check("pyEllPts on the ellipse" forall(p xy(P) abs(((car(p)-3)/2.0)**2+(cadr(p)-3)**2-1) < 1e-12))
  check("pyEllPts odd number" same(pyEllPts(py_Box(-1 -1 1 1) 3) list('(-1 0) list(0.5 sqrt(0.75)) list(0.5 -sqrt(0.75)))))
  P = pyS_Ellipse_genPolygonPoints(py_Box(0 0 1 1) 8 0.01)
  check("genPolygonPoints on the grid" pyCls(P) == 'PointList && same(P '((0 0.5) (0.15 0.85) (0.5 1) (0.85 0.85) (1 0.5) (0.85 0.15) (0.5 0) (0.15 0.15))))

  ; grid
  foreach(k '((0.012 0.005 0.01) (0.013 0.005 0.015) (0.015 0.01 0.02) (0.145 0.01 0.15) (0.025 0.01 0.03) (-0.015 0.01 -0.01) (-0.016 0.01 -0.02) (0.003 0.002 0.004) (1.2344 0.005 1.235)
              (0.0149999999 0.01 0.02) (0.0144 0.01 0.01) (0 0.005 0) (7 2 8) (-7 2 -6) (3.3 0.005 3.3) (1.2344 0 1.234))
    check(sprintf(nil "pySnapG %L" list(car(k) cadr(k))) abs(pySnapG(car(k) cadr(k))-caddr(k)) < 1e-9))

  ; text
  P = pyObj('Text)
  pyCall(P 'setAlignment "centerCenter") check("setAlignment" get(P 'just) == "centerCenter")
  pyCall(P 'setAlignment nil) check("setAlignment None" get(P 'just) == "upperLeft")
  fprintf(log "%s  geometry: %d checks, %d wrong\n" if(zerop(bad) "PASS" "FAIL") n bad)
  close(log))
exit()
