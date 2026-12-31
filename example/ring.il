; the ring oscillator of config/example.toml with its supply (exConf, sgConf: settings).
; Environment: SG_EX = folder in which the library is made.
procedure(exWire(cv pts) schCreateWire(cv "draw" "full" pts 0.0625 0.0625 0))
procedure(exLabel(cv pt txt) let((w) w = car(exWire(cv list(pt car(pt)+0.125:cadr(pt)))) schCreateWireLabel(cv w car(pt)+0.0625:cadr(pt) txt "lowerLeft" "R0" "stick" 0.0625 nil)))
procedure(exInst(cv lib cell name xy prs)
  let((i) i = dbCreateInst(cv dbOpenCellViewByType(lib cell "symbol" nil "r") name xy "R0") foreach(p prs dbReplaceProp(i car(p) "string" cadr(p))) i))
procedure(exPin(i tn) let((b) b = car(setof(x i~>master~>terminals x~>name == tn))~>pins b = car(b)~>fig~>bBox
  car(i~>xy)+(caar(b)+caadr(b))/2 : cadr(i~>xy)+(cadar(b)+cadadr(b))/2))
procedure(exNet(cv i tn net) let((p x) p = exPin(i tn) x = if(car(p) < car(i~>xy) -0.1875 0.1875)
  schCreateWireLabel(cv car(exWire(cv list(p car(p)+x:cadr(p)))) car(p)+x/2:cadr(p) net "lowerCenter" "R0" "stick" 0.0625 nil)))
procedure(exRing()
  let((cv n p v k (r exConf->ring) (lib exConf->ring->library) ln wp)
    unless(ddGetObj(lib) dbCreateLib(lib strcat(getShellEnvVar("SG_EX") "/" lib)) techBindTechFile(ddGetObj(lib) sgConf->library))
    cv = dbOpenCellViewByType(lib r->cell "schematic" "schematic" "w")
    ln = list("l" r->length)  wp = sprintf(nil "%d*wn" r->p_over_n)
    for(i 0 r->stages-1
      k = mod(i+1 r->stages)
      p = exInst(cv sgConf->library r->pmos sprintf(nil "MP%d" i) 1.75*i:1.0 list(list("w" wp) ln))
      n = exInst(cv sgConf->library r->nmos sprintf(nil "MN%d" i) 1.75*i:0.0 list(list("w" "wn") ln))
      foreach(x list(list(p "vdd!") list(n "gnd!"))
        exNet(cv car(x) "G" sprintf(nil "s%d" i)) exNet(cv car(x) "D" sprintf(nil "s%d" k)) exNet(cv car(x) "S" cadr(x)) exNet(cv car(x) "B" cadr(x)))
      v = exInst(cv "analogLib" "cap" sprintf(nil "C%d" i) 1.75*i:-1.25 cons('("c" "cload") nth(i r->start) && list(list("ic" nth(i r->start)))))
      exNet(cv v "PLUS" sprintf(nil "s%d" k)) exNet(cv v "MINUS" "gnd!"))
    v = exInst(cv "analogLib" "vdc" "VDD" -1.75:0.0 '(("vdc" "vdd")))  exNet(cv v "PLUS" "vdd!") exNet(cv v "MINUS" "gnd!")
    v = exInst(cv "analogLib" "gnd" "G0" -1.75:-1.0 nil)  exNet(cv v "gnd!" "gnd!")
    ; the substrate net sub! of the kit is tied to ground here
    v = exInst(cv "analogLib" "vdc" "VSUB" -3.0:0.0 '(("vdc" "0")))  exNet(cv v "PLUS" "sub!") exNet(cv v "MINUS" "gnd!")
    let((r) r = schCheck(cv) dbSave(cv) r)))
