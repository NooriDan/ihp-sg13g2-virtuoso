; make ota: the amplifier of config/ota.toml as schematic and layout, drawn from its table (otConf). Horizontal wires on Metal2 run over the transistors, one per net and
; row; nets with wires in several rows get a vertical wire on Metal3 to the right. Every position comes from the transistor cells themselves.
foreach(f '("settings.il" "ota.il") load(strcat(getShellEnvVar("SG_GEN") "/" f)))
load(strcat(getShellEnvVar("SG_PORT") "/example/ring.il"))
D = otConf->drawing  C = otConf->cell  W2 = D->wire/2.0  otPins = mapcar('car C->pins)
procedure(otRect(cv l b @optional (p "drawing")) dbCreateRect(cv list(l p) b))
procedure(otBox(x y hx hy) list(x-hx:y-hy x+hx:y+hy))
procedure(otShapes(m l) let((r) foreach(s setof(z m~>shapes z~>layerName == l && z~>purpose == "drawing") unless(member(s~>bBox r) r = cons(s~>bBox r)))
  sort(r lambda((a b) caar(a) < caar(b)))))
; tracks: list of (net y xmin xmax) of this layout
otTracks = nil
procedure(otAt(cv net row y x)                            ; a contact from Metal1 to the wire of the net in this row
  let((e (k strcat(net sprintf(nil "|%L|%.3f" row y))))
    otRect(cv "Metal1" otBox(x y W2 W2)) otRect(cv "Via1" otBox(x y D->via/2 D->via/2))
    e = assoc(k otTracks) if(e then rplaca(cddddr(e) max(nth(4 e) x)) rplaca(cdddr(e) min(nth(3 e) x)) else otTracks = cons(list(k net y x x) otTracks))))
procedure(otTap(cv kind net x1 x2 y row)                  ; a row of contacts to the well or the substrate
  let((h) h = D->tap_width/2.0
    otRect(cv "Activ" list(x1:y-h x2:y+h)) when(kind == "p" otRect(cv "pSD" list(x1-D->implant_margin:y-h-D->implant_margin x2+D->implant_margin:y+h+D->implant_margin)))
    otRect(cv "Metal1" list(x1:y-h x2:y+h))
    for(i 0 fix((x2-x1-0.4)/D->contact_pitch) otRect(cv "Cont" otBox(x1+0.2+i*D->contact_pitch y D->contact/2 D->contact/2)))
    otAt(cv net row y x1+0.5) otAt(cv net row y x2-0.5)))
procedure(otLayout(lib)
  let((cv m i x y (row 0) used gused k st gt x2 h right trunks ys names p tmp yg)
    cv = dbOpenCellViewByType(lib C->name "layout" "maskLayout" "w") y = 2.0 right = 0.0
    foreach(r otConf->rows
      row = row+1 x = 0.0 used = nil gused = nil h = 0.0
      foreach(d r->devices
        m = dbOpenCellViewByType(sgConf->library cadr(d) "layout" nil "r")
        i = dbCreateParamInst(cv m car(d) x:y "R0" 1 list(list("w" "string" nth(2 d)) list("l" "string" nth(3 d)) list("ng" "string" nth(4 d))))
        st = otShapes(i~>master "Metal1") gt = otShapes(i~>master "GatPoly") k = 0
        foreach(s st                                      ; strips: source, drain, source, ...
          tmp = nth(if(evenp(k) 7 5) d) unless(member(tmp used) used = append1(used tmp))
          otAt(cv tmp row y+0.4+D->pitch*(length(used)-length(member(tmp used))) x+(caar(s)+caadr(s))/2.0)
          h = max(h cadadr(s)) k = k+1)
        ; the gates: a bar of poly below, contacts, Metal1 and the wire
        tmp = nth(6 d) unless(member(tmp gused) gused = append1(gused tmp))
        yg = y-D->gate_track  x2 = x+(caar(car(gt))+caadr(car(gt)))/2.0
        otRect(cv "GatPoly" list(x+caar(car(gt)):y-cadr(D->poly_bar) x+caadr(car(last(gt))):y-car(D->poly_bar)))
        foreach(g gt otRect(cv "Cont" otBox(x+(caar(g)+caadr(g))/2.0 yg D->contact/2 D->contact/2)))
        otRect(cv "Metal1" list(x2-W2:yg-W2 x+(caar(car(last(gt)))+caadr(car(last(gt))))/2.0+W2:yg+W2))
        k = D->pitch*(length(gused)-length(member(tmp gused)))
        otRect(cv "Metal1" list(x2-W2:yg-k-W2 x2+W2:yg+W2)) otAt(cv tmp list(row "g") yg-k x2)
        x2 = x+caadr(car(last(st)))  right = max(right x2) x = x2+D->device_gap)
      case(r->tap ("below" otTap(cv "p" r->bulk 0.0 right 0.0 "tap"))
        ("above" otTap(cv "n" r->bulk 0.0 right y+h+1.0 "tap")
          otRect(cv "NWell" list(-D->well_margin:y-D->well_margin right+D->well_margin:y+h+1.0+D->well_margin))))
      y = y+h+D->row_gap)
    ; the vertical wires
    foreach(e otTracks unless(member(cadr(e) names) names = cons(cadr(e) names)))
    k = 0
    foreach(n sort(names 'alphalessp)
      ys = setof(e otTracks cadr(e) == n)
      when(length(ys) > 1
        k = k+1 x = right+D->pitch*(k+1)
        foreach(e ys rplaca(cddddr(e) x) otRect(cv "Via2" otBox(x nth(2 e) D->via/2 D->via/2)))
        otRect(cv "Metal3" list(x-W2:apply('min mapcar('caddr ys))-W2 x+W2:apply('max mapcar('caddr ys))+W2)))
      foreach(e ys p = otRect(cv "Metal2" list(nth(3 e)-W2:nth(2 e)-W2 nth(4 e)+W2:nth(2 e)+W2)))
      when(member(n otPins)
        dbCreateLabel(cv '("Metal2" "text") nth(3 car(ys)):nth(2 car(ys)) n "centerCenter" "R0" "roman" 0.2)
        dbCreatePin(dbCreateNet(cv n) otRect(cv "Metal2" p~>bBox "pin")) dbCreateTerm(dbFindNetByName(cv n) n cadr(assoc(n C->pins)))))
    dbSave(cv) cv))
procedure(otSchematic(lib)
  let((cv i (x 0.0) (y 0.0) k)
    cv = dbOpenCellViewByType(lib C->name "schematic" "schematic" "w")
    foreach(r otConf->rows x = 0.0
      foreach(d r->devices
        i = exInst(cv sgConf->library cadr(d) car(d) x:y list(list("w" nth(2 d)) list("l" nth(3 d)) list("ng" nth(4 d))))
        foreach(p list(list("D" nth(5 d)) list("G" nth(6 d)) list("S" nth(7 d)) list("B" r->bulk)) exNet(cv i car(p) cadr(p))) x = x+2.0)
      y = y+1.75)
    k = 0 foreach(p C->pins
      schCreatePin(cv schCreatePinMaster(cadr(p)) car(p) cadr(p) nil -2.0:0.5*k "R0") exLabel(cv -2.0:0.5*k car(p)) k = k+1)
    let((r) r = schCheck(cv) dbSave(cv) r)))
procedure(schCreatePinMaster(dir) dbOpenCellViewByType("basic" case(dir ("input" "ipin") ("output" "opin") (t "iopin")) "symbol" nil "r"))
let((log lib)
  log = outfile("./ota.txt") lib = C->library
  unless(ddGetObj(lib) dbCreateLib(lib strcat(getShellEnvVar("SG_EX") "/" lib)) techBindTechFile(ddGetObj(lib) sgConf->library))
  fprintf(log "schematic %L\n" errset(otSchematic(lib) t)) fprintf(log "%L\n" errset.errset)
  fprintf(log "layout %L\n" errset(otLayout(lib)~>bBox t)) fprintf(log "%L\n" errset.errset)
  close(log))
exit()
