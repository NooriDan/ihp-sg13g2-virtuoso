; Builds one library of cells from data.il (cells/generate.py). Run in batch: virtuoso -nograph -replay cells/build.il
; Environment: SGC_LIB = name of the library, SGC_DIR = folder with data.il, SG_GEN = folder with the kit's settings and viewlib.il.
; The layouts are in the library already (strmin); sgcPins turns their labels and pin shapes into terminals.
; the kit loads its own settings when it is first used: now, so that it does not happen in the middle of the work
load(strcat(getShellEnvVar("SG_GEN") "/settings.il")) techGetTechFile(ddGetObj(sgConf->library)) load(strcat(getShellEnvVar("SG_GEN") "/viewlib.il"))
sgcLib = getShellEnvVar("SGC_LIB") sgcLog = outfile(strcat(getShellEnvVar("SGC_DIR") "/build.txt")) sgcN = makeTable("count" 0) sgcMasters = makeTable("master" nil)
procedure(sgcCount(what) sgcN[what] = sgcN[what]+1)
procedure(sgcFail(cell text) fprintf(sgcLog "FAIL  %s: %s\n" cell text))
procedure(sgcSymbol(cell pins lines arcs solid texts names short order)
  let((cv dev bb net fig r n k)
    cv = dbOpenCellViewByType(sgcLib cell "symbol" "schematicSymbol" "w") dev = '("device" "drawing") k = 3.141592653589793/180.0
    foreach(l lines dbCreateLine(cv dev l))
    foreach(l solid dbCreatePolygon(cv '("device" "drawing2") l))
    foreach(a arcs r = caddr(a)
      if(abs(nth(4 a)) >= 360 dbCreateEllipse(cv dev list(car(a)-r:cadr(a)-r car(a)+r:cadr(a)+r))
        let((pts) for(i 0 24 pts = cons(car(a)+r*cos((nth(3 a)+nth(4 a)*i/24.0)*k):cadr(a)+r*sin((nth(3 a)+nth(4 a)*i/24.0)*k) pts)) dbCreateLine(cv dev pts))))
    bb = cv~>bBox
    foreach(p pins
      r = cadr(p) fig = dbCreateRect(cv '("pin" "drawing") list(car(r)-0.0125:cadr(r)-0.0125 car(r)+0.0125:cadr(r)+0.0125))
      net = dbCreateNet(cv car(p)) dbCreateTerm(net car(p) caddr(p)) dbCreatePin(net fig))
    bb = list(min(caar(bb) caar(cv~>bBox)):min(cadar(bb) cadar(cv~>bBox)) max(caadr(bb) caadr(cv~>bBox)):max(cadadr(bb) cadadr(cv~>bBox)))
    dbCreateRect(cv '("instance" "drawing") bb)                 ; before the texts, which may be wider
    foreach(x texts dbCreateLabel(cv '("pin" "label") car(x) cadr(x) caddr(x) "R0" "stick" nth(3 x)))
    schCreateSymbolLabel(cv car(names) "instance label" "cdsName()" "lowerLeft" "R0" "stick" 0.0625 "ILLabel")
    dbCreateLabel(cv '("device" "label") cadr(names) short "lowerLeft" "R0" "stick" 0.0625)
    dbReplaceProp(cv "instNamePrefix" "string" "I")
    when(order dbReplaceProp(cv "portOrder" "ILList" order))
    dbSave(cv) dbClose(cv) sgcCount("symbol")))
procedure(sgcWire(cell)                                          ; the wire pieces of the memories: a small resistor in Spectre, a device of the netlist for LVS
  let((old (o sgConf->library)) old = sgConf->symbolText sgConf->library = sgcLib
    sgSymbol(cell '(("PLUS" (0 0.1875) "inputOutput") ("MINUS" (0 -0.1875) "inputOutput"))
      '((line nil ((0 0.1875) (0 0.125))) (line nil ((0 -0.1875) (0 -0.125))) (rect nil ((-0.03 -0.125) (0.03 0.125)))) 2 "R")
    sgCdf(cell '(("w" "string" "0.26u" "Width" nil "m" nil) ("l" "string" "0.6u" "Length" nil "m" nil))
      list("R" '("PLUS" "MINUS") cell '(("w" "w") ("l" "l"))) '("resistor" ("PLUS" "MINUS") (("r" "c" "0.2"))) "w l")
    sgConf->library = o sgConf->symbolText = old))
procedure(sgcMaster(lib cell) let((k) k = strcat(lib "/" cell) sgcMasters[k] || (sgcMasters[k] = dbOpenCellViewByType(lib cell "symbol" nil "r"))))
procedure(sgcPinMaster(kind) sgcMasters[kind] || (sgcMasters[kind] = dbOpenCellViewByType("basic" kind "symbol" nil "r")))
procedure(sgcSchematic(cell insts wires labels pins)
  let((cv inst w r)
    cv = dbOpenCellViewByType(sgcLib cell "schematic" "schematic" "w")
    foreach(i insts
      inst = dbCreateInst(cv sgcMaster(car(i) cadr(i)) caddr(i) nth(3 i) nth(4 i))
      foreach(p nth(5 i) dbReplaceProp(inst car(p) "string" cadr(p))))
    foreach(p wires schCreateWire(cv "draw" "full" p 0.0625 0.0625 0))
    foreach(l labels                                             ; the wire is looked up now: Virtuoso joins and splits wires as they are drawn
      w = car(setof(x dbGetOverlaps(cv list(cadr(l) cadr(l)) '("wire" "drawing")) !listp(x) && member(x~>objType '("line" "path"))))
      unless(w sgcFail(cell sprintf(nil "no wire below the label %s" caddr(l))))
      schCreateWireLabel(cv w cadr(l) caddr(l) nth(3 l) nth(4 l) "stick" 0.0625 nil))
    foreach(p pins schCreatePin(cv sgcPinMaster(cadr(p)) car(p) case(cadr(p) ("ipin" "input") ("opin" "output") (t "inputOutput")) nil caddr(p) nth(3 p)))
    r = schCheck(cv) dbSave(cv)
    unless(r == '(0 0) fprintf(sgcLog "check %s: %L %L\n" cell r let((s) foreach(m cv~>markers s = cons(list(m~>msg m~>bBox) s)) s)))
    unless(car(r) == 0 sgcFail(cell sprintf(nil "%d errors when the schematic was checked" car(r)))) dbClose(cv) sgcCount("schematic")))
procedure(sgcAbstract(cell size origin kind symmetry site pins obs)
  let((cv net fig names)
    cv = dbOpenCellViewByType(sgcLib cell "abstract" "maskLayout" "w")
    names = '((("core") "core") (("core" "feedthru") "core") (("core" "spacer") "coreSpacer") (("core" "antennacell") "coreAntenna") (("core" "tiehigh") "coreTieHigh") (("core" "tielow") "coreTieLow")
      (("pad") "pad") (("pad" "spacer") "padSpacer") (("pad" "input") "padInput") (("pad" "output") "padOutput") (("pad" "inout") "padInOut") (("pad" "power") "padPower") (("pad" "areaio") "padAreaIO") (("endcap" "bottomleft") "endcapBottomLeft") (("endcap" "topleft") "endcapTopLeft") (("block") "block"))
    if(assoc(kind names) errset(cv~>cellType = cadr(assoc(kind names))) || (cv~>cellType = car(kind)) sgcFail(cell sprintf(nil "unknown LEF class %L" kind)))
    foreach(p pins
      net = dbCreateNet(cv car(p)) dbCreateTerm(net car(p) cadr(p))
      unless(caddr(p) == "signal" net~>sigType = if(caddr(p) == "power" "supply" caddr(p)))
      foreach(r nth(3 p) fig = dbCreateRect(cv list(car(r) "pin") list(nth(1 r):nth(2 r) nth(3 r):nth(4 r))) dbCreatePin(net fig)))
    foreach(r obs dbCreateLayerBlockage(cv car(r) "routing" list(nth(1 r):nth(2 r) nth(3 r):nth(2 r) nth(3 r):nth(4 r) nth(1 r):nth(4 r))))
    dbCreatePRBoundary(cv let(((x -car(origin)) (y -cadr(origin))) list(x:y x+car(size):y x+car(size):y+cadr(size) x:y+cadr(size))))
    dbReplaceProp(cv "lefClass" "string" buildString(kind)) dbReplaceProp(cv "lefSymmetry" "string" symmetry) dbReplaceProp(cv "lefSite" "string" site)
    dbSave(cv) dbClose(cv) sgcCount("abstract")))
procedure(sgcPins(cell pins)                                     ; a label on <metal> text over a shape on <metal> pin makes that shape a pin
  let((cv way net fig done (none 0) at m hit)
    when(ddGetObj(sgcLib cell "layout")
      cv = dbOpenCellViewByType(sgcLib cell "layout" nil "a") done = makeTable("net" nil)
      foreach(s setof(x cv~>shapes x~>objType == "label" && cadr(x~>lpp) == "text")
        when(way = assoc(s~>theLabel pins)
          at = s~>xy m = car(s~>lpp)
          hit = setof(x dbGetOverlaps(cv list(at at) list(m "pin")) !listp(x) && !x~>pin)
          if(hit then
            net = dbFindNetByName(cv car(way)) || dbCreateNet(cv car(way))
            unless(dbFindTermByName(cv car(way)) dbCreateTerm(net car(way) cadr(way)))
            foreach(f hit dbCreatePin(net f)) done[car(way)] = t
          else unless(setof(x dbGetOverlaps(cv list(at at) list(m "pin")) !listp(x) && x~>pin) none = none+1))))
      dbSave(cv) dbClose(cv) sgcCount("layout")
      fprintf(sgcLog "pins %s %d of %d, labels without a pin shape %d: missing %L\n" cell length(setof(p pins done[car(p)])) length(pins) none foreach(mapcar p setof(p pins !done[car(p)]) car(p))))))
procedure(sgcBoundary()                                          ; stream in makes the outline an object of its own, which stream out leaves away unless it is told to: as a shape it stays
  foreach(c ddGetObj(sgcLib)~>cells
    when(ddGetObj(sgcLib c~>name "layout")
      let((cv) cv = dbOpenCellViewByType(sgcLib c~>name "layout" nil "a")
        when(cv~>prBoundary dbCreatePolygon(cv '("prBoundary" "boundary") cv~>prBoundary~>points) dbSave(cv) sgcCount("outline")) dbClose(cv)))))
sgcOutlines = nil procedure(sgcOutline(cell size origin) sgcOutlines = cons(list(cell size origin) sgcOutlines))
procedure(sgcMissing()                                           ; a layout without an outline in IHP's file, as the memories, gets the one of the LEF file, not as a shape: the stream file stays IHP's
  foreach(o sgcOutlines let((cv (x -car(caddr(o))) (y -cadr(caddr(o)))) cv = dbOpenCellViewByType(sgcLib car(o) "layout" nil "a")
    unless(cv~>prBoundary dbCreatePRBoundary(cv list(x:y x+car(cadr(o)):y x+car(cadr(o)):y+cadr(cadr(o)) x:y+cadr(cadr(o)))) dbSave(cv) sgcCount("outline from LEF")) dbClose(cv))))
procedure(sgcInternal(cells)                                     ; the Library Manager shows the sub-blocks in a category of their own
  when(cells let((cat) cat = ddCatOpen(ddGetObj(sgcLib) "internal" "w") foreach(c cells when(ddGetObj(sgcLib c) ddCatAddItem(cat c "cell"))) ddCatSave(cat) ddCatClose(cat))))
fprintf(sgcLog "load %L\n" errset(load(strcat(getShellEnvVar("SGC_DIR") "/data.il")) t))
fprintf(sgcLog "err %L\n" errset.errset)
fprintf(sgcLog "outlines %L\n" errset(progn(sgcBoundary() sgcMissing() t) t))
foreach(k sgcN fprintf(sgcLog "views %s %d\n" k sgcN[k]))
close(sgcLog)
exit()
