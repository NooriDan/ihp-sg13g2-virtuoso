; make ota: the layout of the amplifier, from [layout] of config/ota.toml. Three rows of transistors on one axis (x = 0), from the bottom: mirror, input pair,
; load. Metal1 lies in the rows and on the rings, Metal2 runs up and down, Metal3 left and right; the two supply rails are Metal1 and Metal2.
; Every position follows from the parameters and from the transistor cells, whose strips and gates are measured.
load(strcat(getShellEnvVar("SG_GEN") "/settings.il")) load("./ota_conf.il")
Y = otConf->layout  C = otConf->cell
procedure(loGrid(v) round(v/0.005)*0.005)
procedure(loRect(l x1 y1 x2 y2 @optional (p "drawing"))
  dbCreateRect(loCv list(l p) list(loGrid(min(x1 x2)):loGrid(min(y1 y2)) loGrid(max(x1 x2)):loGrid(max(y1 y2)))))
procedure(loBox(l x y w h) loRect(l x-w/2.0 y-h/2.0 x+w/2.0 y+h/2.0))
procedure(loColumn(l x w y1 y2) loRect(l x-w/2.0 y1 x+w/2.0 y2))
procedure(loMirror(x) if(x == 0 list(x) list(-x x)))                       ; both halves
procedure(loVias(l x y) foreach(d '(-1 1) loBox(l x+d*(Y->via+Y->via_space)/2.0 y Y->via Y->via)))
procedure(loContacts(x y) foreach(d '(-1 1) loBox("Cont" x+d*(Y->contact+Y->contact_space)/2.0 y Y->contact Y->contact)))
; a landing pad on some metals with two vias side by side
procedure(loLanding(x y metals vias) foreach(m metals loBox(m x y car(Y->landing) cadr(Y->landing))) foreach(v vias loVias(v x y)))
; contacts in a line between two points, evenly spread
procedure(loLine(x1 y1 x2 y2)
  let((n (d max(x2-x1 y2-y1)))
    n = fix(d/Y->contact_pitch)
    for(i 0 n loBox("Cont" x1+(x2-x1)*i/float(max(n 1)) y1+(y2-y1)*i/float(max(n 1)) Y->contact Y->contact))))
; one bar of a ring: diffusion with contacts, Metal1, and the implant of a contact to the substrate
procedure(loBar(kind x1 y1 x2 y2)
  let((m)
    m = Y->ring/2.0
    loRect("Activ" x1 y1 x2 y2) loRect("Metal1" x1 y1 x2 y2)
    when(kind == "p" loRect("pSD" x1-Y->implant y1-Y->implant x2+Y->implant y2+Y->implant))
    if(x2-x1 > y2-y1 loLine(x1+m (y1+y2)/2.0 x2-m (y1+y2)/2.0) loLine((x1+x2)/2.0 y1+0.25 (x1+x2)/2.0 y2-0.25))))
; a closed ring: bars at the heights ys, side bars between them
procedure(loRing(kind ys x)
  let((r) r = Y->ring
    foreach(y ys loBar(kind -x-r y x+r y+r))
    for(i 0 length(ys)-2 foreach(s '(-1 1) loBar(kind min(s*x s*(x+r)) nth(i ys)+r max(s*x s*(x+r)) nth(i+1 ys))))))
; a row of transistors. fingers: the device of each gate; nets: the net of each strip of diffusion. A kit cell holds the fingers of one device side by side
; that have a common drain. Returns (y of the lower edge of the diffusion, upper edge, pitch, half width, half of the gate length, width of a strip)
procedure(loRow(r y)
  let((m probe g (k 0) n d p a x0 cells w size (count makeTable("count" 0)))
    d = cadr(assoc(car(r->fingers) otConf->devices))  size = atof(d->l)
    m = dbOpenCellViewByType(sgConf->library d->cell "layout" nil "r")
    procedure(loInst(d name fingers xy orient)
      dbCreateParamInst(loCv dbOpenCellViewByType(sgConf->library d->cell "layout" nil "r") name xy orient 1
        list(list("w" "string" sprintf(nil "%gu" atof(d->w)*fingers/atoi(d->ng))) list("l" "string" d->l) list("ng" "string" sprintf(nil "%d" fingers)))))
    ; measure a cell of one finger
    probe = loInst(d "probe" 1 0:0 "R0")
    g = sort(setof(z probe~>master~>shapes z~>layerName == "Metal1" && z~>purpose == "drawing") lambda((a b) caar(a~>bBox) < caar(b~>bBox)))
    a = xCoord(centerBox(car(g)~>bBox))  p = xCoord(centerBox(car(last(g))~>bBox))-a
    w = cadadr(car(g)~>bBox)-cadar(car(g)~>bBox)
    dbDeleteObject(probe)
    n = length(r->fingers)  x0 = -n*p/2.0
    while(k < n
      let((name (f 1) net)
        name = nth(k r->fingers)  d = cadr(assoc(name otConf->devices))  net = nth(k+1 r->nets)
        ; two fingers in one cell when they share their drain
        when(k+1 < n && nth(k+1 r->fingers) == name && net == car(d->nets) && nth(k r->nets) == caddr(d->nets) && length(setof(z r->fingers z == name)) > 2 f = 2)
        count[name] = count[name]+1
        if(nth(k r->nets) == caddr(d->nets)
          loInst(d sprintf(nil "%s_%d" name count[name]) f loGrid(x0+k*p-a):y "R0")
          loInst(d sprintf(nil "%s_%d" name count[name]) f loGrid(x0+(k+1)*p+a):y "MY"))       ; the drain at the left
        k = k+f))
    list(nil 'y1 y 'y2 y+w 'pitch p 'n n 'half n*p/2.0+a 'gate size/2.0 'strip 2*(xCoord(centerBox(car(g)~>bBox))-caar(car(g)~>bBox)))))
procedure(loX(row k) (k-row->n/2.0)*row->pitch)                             ; the strip of diffusion k, from the left
procedure(loGate(row k) loX(row k)+row->pitch/2.0)                          ; the gate right of it
procedure(loMetal(row k y1 y2) loColumn("Metal1" loX(row k) row->strip y1 y2))   ; the Metal1 of a strip, longer
; the gates first to last joined by a strip of poly below them
procedure(loStrip(row y first last)
  loRect("GatPoly" loGate(row first)-row->gate y loGate(row last)+row->gate y+Y->strip)
  for(k first last loColumn("GatPoly" loGate(row k) 2*row->gate y row->y1)))
; the two dummies of a row: a pad of poly below each gate and Metal1 from there to the ring, which the outer diffusion joins
procedure(loDummies(row y ring)
  let((x w c) x = loGate(row row->n-1)-row->gate  w = max(2*row->gate car(Y->landing))  c = x+w/2.0
    foreach(s '(-1 1)
      loRect("GatPoly" s*x y s*(x+w) y+Y->strip) loRect("GatPoly" s*x y s*(x+2*row->gate) row->y1)
      loContacts(s*c y+Y->strip/2.0)
      loRect("Metal1" s*(c-(Y->contact+Y->contact_space/2.0)-0.02) y s*(ring+0.05) y+Y->strip)
      loColumn("Metal1" s*loX(row row->n) row->strip y row->y1))))
procedure(loPin(net l x1 y1 x2 y2)
  dbCreateLabel(loCv list(l "text") if(x1 > 0 x2-0.05 x1+0.05):(y1+y2)/2.0 net if(x1 > 0 "centerRight" "centerLeft") "R0" otConf->style->font otConf->style->layout_pin)
  dbCreatePin(dbCreateNet(loCv net) loRect(l x1 y1 x2 y2 "pin"))
  dbCreateTerm(dbFindNetByName(loCv net) net cadr(assoc(net otConf->cell->pins))))
; the vertical wire of a drain that the pair and the load share: two vias in each row, Metal2 between them
procedure(loDrain(x pair load)
  let((v) v = Y->via+Y->via_space
    foreach(y list(pair->y2-0.19-v pair->y2-0.19 load->y1+0.19 load->y1+0.19+v) loBox("Via1" x y Y->via Y->via))
    loColumn("Metal1" x Y->wire pair->y2-0.8 pair->y2) loColumn("Metal1" x Y->wire load->y1 load->y1+0.8)
    loColumn("Metal2" x Y->wire pair->y2-0.8 load->y1+0.8)))
procedure(loBus(net y x1 x2 xs)                                             ; Metal3 with a landing on Metal2 at each of xs
  loRect("Metal3" x1 y-Y->wire/2.0 x2 y+Y->wire/2.0) foreach(x xs loLanding(x y '("Metal2" "Metal3") '("Via2"))))
procedure(loRails(edge)
  let((free n y) free = Y->rail-Y->ring/2.0-Y->contact/2.0
    n = fix((free-0.019+Y->via_space)/(Y->via+Y->via_space))
    foreach(y0 list(0 loTop-Y->rail) foreach(m '("Metal1" "Metal2") loRect(m -edge y0 edge y0+Y->rail)))
    for(i 0 n-1 y = free/2.0+(i-(n-1)/2.0)*(Y->via+Y->via_space)
      for(k 0 fix((2*edge-0.6)/0.8) let((x) x = 0.8*(k-fix((2*edge-0.6)/0.8)/2.0) loBox("Via1" x y Y->via Y->via) loBox("Via1" x loTop-y Y->via Y->via))))))
procedure(otLayout(lib)
  let((r s h mirror pair load y ym yp yl yt bar b1 b2 n1 x edge half outer well in nn d1 out bias)
    loCv = dbOpenCellViewByType(lib C->name "layout" "maskLayout" "w")
    r = Y->ring  s = Y->strip  half = s/2.0  h = Y->clear
    ; the rows with their strips of poly, upwards
    ym = Y->rail+h                         mirror = loRow(car(Y->rows) ym+s+h)
    bar = mirror->y2+Y->gap                yt = bar+r+Y->bar_space              ; the bar of the ring between the rows, the wire of the tail
    yp = yt+Y->tail+h+s+h                  pair = loRow(cadr(Y->rows) yp+s+Y->rise)
    b1 = pair->y2+Y->gap                   n1 = b1+r+Y->space
    yl = n1+r+h                            load = loRow(caddr(Y->rows) yl+s+Y->rise)
    b2 = load->y2+Y->gap                   loTop = b2+Y->rail
    x = max(mirror->half pair->half load->half)+Y->gap  outer = x+r+Y->well  edge = outer+0.01
    ; the rings, the well and the rails
    loRing("p" list(Y->rail-r bar b1) x)   loRing("n" list(n1 b2) x)
    well = min(0.25 Y->space/2.0)          loRect("NWell" -outer n1-well outer b2+r+Y->well)
    foreach(q '(-1 1) loRect("Metal1" q*x 0 q*(x+r) Y->rail))
    loRails(edge)
    ; the dummies
    loDummies(mirror ym x) loDummies(pair yp x) loDummies(load yl x)
    ; mirror: sources to the ring above, drains of the diode down to the strip of the gates
    foreach(k '(2 4) loMetal(mirror k mirror->y2 bar))
    loStrip(mirror ym 1 4)  bias = loGate(mirror 4)+0.34
    foreach(q '(-1 1)
      loContacts(q*(loGate(mirror 4)+0.17) ym+half)  loRect("Metal1" q*(loGate(mirror 4)-0.13) ym q*(loX(mirror 5)+0.15) ym+s)
      loLanding(q*bias ym+half '("Metal1" "Metal2") '("Via1")))
    foreach(k '(1 5) loMetal(mirror k ym mirror->y1))
    loBus("ibias" ym+half -edge bias+car(Y->landing)/2.0 list(-bias bias))
    ; tail: the sources of the pair down to one wire, a strap on the axis to the drain of the current source
    foreach(k '(1 3 5 7 9) loMetal(pair k yt pair->y1))
    loRect("Metal1" loX(pair 1)-pair->strip/2.0 yt loX(pair 9)+pair->strip/2.0 yt+Y->tail)
    loLanding(0 yt+Y->tail/2.0 '("Metal2") '("Via1"))
    loColumn("Metal2" 0 Y->strap mirror->y2-1.2 yt+Y->tail)  loColumn("Metal1" 0 Y->strap mirror->y2-1.2 mirror->y2)
    foreach(i '(0 1 2) loBox("Via1" 0 mirror->y2-0.23-i*(Y->via+Y->via_space) Y->via Y->via))
    ; inputs: two gates to a strip, its contacts below the drain between them
    foreach(g '((1 2) (3 4) (5 6) (7 8)) loStrip(pair yp car(g) cadr(g)))
    in = loX(pair 8)  nn = loX(pair 6)  y = yt+Y->tail+h
    foreach(k list(-in -nn nn in) loContacts(k yp+half) loLanding(k yp+half '("Metal1" "Metal2") '("Via1")))
    foreach(k list(-in in) loColumn("Metal2" k 0.3 y yp+s))
    loBus("inp" y+half -edge in+car(Y->landing)/2.0 list(-in in))
    loBus("inn" yp+half -edge nn+car(Y->landing)/2.0 list(-nn nn))
    ; load: sources up to the rail, all gates on one strip, which the drains of the diode meet
    foreach(k '(1 3 5 7 9) loMetal(load k load->y2 b2))
    loStrip(load yl 1 8)  d1 = loX(load 8)  out = loX(load 6)
    foreach(k list(-d1 d1) loContacts(k yl+half) loBox("Metal1" k yl+half car(Y->landing) s))
    foreach(k '(2 8) loMetal(load k yl load->y1))
    ; the drains, and their wires above the bars of the two rings
    foreach(k list(-d1 -out out d1) loDrain(k pair load))
    loBus("d1" n1+r/2.0 -d1-car(Y->landing)/2.0 d1+car(Y->landing)/2.0 list(-d1 d1))
    loBus("out" b1+r/2.0 -d1-car(Y->landing)/2.0 edge list(-out out))
    ; pins at the edge
    foreach(p list(list("ibias" ym+half) list("inp" y+half) list("inn" yp+half)) loPin(car(p) "Metal3" -edge cadr(p)-Y->wire/2.0 -edge+0.3 cadr(p)+Y->wire/2.0))
    loPin("out" "Metal3" edge-0.3 b1+r/2.0-Y->wire/2.0 edge b1+r/2.0+Y->wire/2.0)
    loPin(C->ground "Metal2" -edge 0 edge Y->rail)  loPin(C->supply "Metal2" -edge loTop-Y->rail edge loTop)
    ; a box round each row and its name beside the cell, for the reader only: the layer is not in the stream file
    foreach((q w) list(mirror pair load) Y->rows
      dbCreateRect(loCv '("annotate" "drawing") list(-q->half-0.15:q->y1-0.15 q->half+0.15:q->y2+0.15))
      dbCreateLabel(loCv '("annotate" "drawing") edge+0.5:(q->y1+q->y2)/2.0 w->name "centerLeft" "R0" otConf->style->font otConf->style->layout_box))
    dbCreateRect(loCv '("prBoundary" "drawing") list(-edge:0 edge:loTop))
    dbSave(loCv) loCv))
let((log) log = outfile("./layout.txt")
  fprintf(log "layout %L\n" errset(otLayout(C->library)~>bBox t)) fprintf(log "%L\n" errset.errset) close(log))
exit()
