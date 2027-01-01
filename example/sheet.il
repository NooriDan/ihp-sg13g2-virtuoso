; Draws a schematic or a symbol from a table of config/ota.toml. All coordinates there are whole steps of the grid (shU inch).
; Used by example/ota.il; the tables are described in config/ota.toml.
shU = 0.0625
procedure(shPoint(x y) shU*x:shU*y)
; the middle of a terminal of an instance on the sheet
procedure(shTerminal(i name)
  let((k)
    k = car(setof(x i~>master~>terminals x~>name == name)) || error("%s has no terminal %s" i~>name name)
    dbTransformPoint(centerBox(car(k~>pins)~>fig~>bBox) i~>transform)))
; a coordinate of a path: a number, "M1.D" or the name of a pin. pick: car for x, cadr for y
procedure(shPart(cv s pins pick)
  let((w i)
    cond(
      (rexMatchp("^[-0-9.]+$" s) shU*atof(s))
      ((i = assoc(s pins)) shU*funcall(pick cadr(i)))
      (t w = parseString(s ".")
         i = dbFindAnyInstByName(cv car(w)) || error("no instance %s" car(w))
         funcall(pick shTerminal(i cadr(w)))))))
; "a/b": x of a and y of b; "a": both of a
procedure(shPosition(cv s pins)
  let((w) w = parseString(s "/")  shPart(cv car(w) pins 'car):shPart(cv car(last(w)) pins 'cadr)))
procedure(shInstance(cv lib cell name place values)
  let((i)
    i = dbCreateInst(cv dbOpenCellViewByType(lib cell "symbol" nil "r") name shPoint(car(place) cadr(place)) caddr(place))
    foreach(v values dbReplaceProp(i car(v) "string" cadr(v)))
    i))
procedure(shWires(cv table pins)
  foreach(net table
    foreach(path cdr(net)
      let((p) p = mapcar(lambda((s) shPosition(cv s pins)) parseString(path))
        for(k 1 length(p)-1
          unless(car(nth(k p)) == car(nth(k-1 p)) || cadr(nth(k p)) == cadr(nth(k-1 p)) error("net %s: the path %s is not at right angles" car(net) path))
          schCreateWire(cv "draw" "full" list(nth(k-1 p) nth(k p)) shU shU 0.0))))))
procedure(shLabel(cv name x y)                             ; the name of a net, on the wire at this place
  let((p w b)
    p = shPoint(x y)
    w = car(setof(s cv~>shapes s~>layerName == "wire" && s~>objType == "line" && (b = s~>bBox)
      && caar(b)-0.001 <= car(p) && caadr(b)+0.001 >= car(p) && cadar(b)-0.001 <= cadr(p) && cadadr(b)+0.001 >= cadr(p)))
    unless(w error("no wire below the label %s" name))
    b = w~>bBox
    if(caadr(b)-caar(b) > 0.01 then schCreateWireLabel(cv w car(p):cadr(p)+0.0125 name "lowerLeft" "R0" stStyle->font stSize('net) nil)
      else schCreateWireLabel(cv w car(p)+0.0125:cadr(p) name "lowerLeft" "R0" stStyle->font stSize('net) nil))))
procedure(shPins(cv pins places)
  foreach(p pins
    let((at (kind cadr(p))) at = cadr(assoc(car(p) places))
      schCreatePin(cv dbOpenCellViewByType("basic" case(kind ("input" "ipin") ("output" "opin") (t "iopin")) "symbol" nil "r") car(p) kind nil shPoint(car(at) cadr(at)) "R0"))))
procedure(shBox(b) list(shPoint(nth(0 b) nth(1 b)) shPoint(nth(2 b) nth(3 b))))
procedure(shSymbol(lib cell prefix pins table)
  let((cv fig a)
    cv = dbOpenCellViewByType(lib cell "symbol" "schematicSymbol" "w")
    foreach(l table->lines
      dbCreateLine(cv '("device" "drawing") let((r) while(l r = cons(shPoint(car(l) cadr(l)) r) l = cddr(l)) reverse(r))))
    foreach(p pins
      a = cadr(assoc(car(p) table->pins))
      dbCreateLine(cv '("device" "drawing") list(shPoint(nth(0 a) nth(1 a)) shPoint(nth(2 a) nth(3 a))))
      fig = dbCreateRect(cv '("pin" "drawing") list(shPoint(nth(0 a)-0.4 nth(1 a)-0.4) shPoint(nth(0 a)+0.4 nth(1 a)+0.4)))
      dbCreateTerm(dbCreateNet(cv car(p)) car(p) cadr(p)) dbCreatePin(dbFindNetByName(cv car(p)) fig car(p)))
    dbCreateRect(cv '("instance" "drawing") cv~>bBox)
    foreach(n table->names stText(cv shPoint(nth(1 n) nth(2 n)) car(n) 'pin nth(3 n)))
    a = table->cell  stText(cv shPoint(car(a) cadr(a)) "[@cellName]" 'cell "centerCenter")~>labelType = "NLPLabel"
    a = table->instance  stText(cv shPoint(car(a) cadr(a)) "[@instanceName]" 'symInst)~>labelType = "NLPLabel"
    dbReplaceProp(cv "instNamePrefix" "string" prefix)
    dbSave(cv) cv))
