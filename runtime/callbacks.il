; CDF callback and CDL netlist procedure of the SG13G2 library.
; Lengths are put on the 5 nm grid, so that schematic, layout and netlist hold the same number.
procedure(sgCB(name)
  let((p v g)
    p = when(boundp('cdfgData) && cdfgData get(cdfgData name))
    when(p && p~>units == "lengthMetric" && stringp(p~>value)
      v = car(errset(cdfParseFloatString(p~>value)))
      when(numberp(v)                             ; an expression or variable is left alone
        g = round(v/5e-9)*5e-9
        when(abs(g-v) > 1e-13
          warn("%s: %s is not on the 5 nm grid, set to %s\n" name p~>value sgNum(g))
          p~>value = sgNum(g))))
    t))
procedure(sgNum(v)                                ; metres -> "0.345u"
  sprintf(nil "%.10gu" v*1e6))
; --- CDL netlister. nd is the netlister's record of the instance:  sim: simInfo, ~>cdf effective CDF, ~>simName printed name.
procedure(sgVal(nd n)
  let((p v)
    p = get(cdfGetInstCDF(nd~>inst) n)
    v = when(p p~>value)
    cond((stringp(v) v) (fixp(v) sprintf(nil "%d" v)) (floatp(v) sprintf(nil "%g" v)) (v == t "1") (t nil))))
procedure(sgF(nd n) let((v) v = sgVal(nd n) if(v cdfParseFloatString(v) 0.0)))
; Prints one device line in the form the LVS deck of the kit reads: <letter><name> nodes model name=value ...
procedure(sgCdlPrim(nd)
  let((sim line v w l r)
    sim = nd~>sim
    if(get(sim 'namePrefix) == "*" then artFprintf(nd~>fd~>fp "%s" sprintf(nil "* %s %s: not an LVS device\n" nd~>inst~>name get(sim 'modelName)))
    else
      line = nd~>simName
      foreach(n get(sim 'sgNodes)
        line = strcat(line " " if(substring(n 1 1) == "=" sgVal(nd substring(n 2)) || "sub!" hnlMapNetName(hnlNetNameOnTerm(n 0)))))
      line = strcat(line " " get(sim 'modelName))
      foreach(p get(sim 'sgParams)
        w = sgF(nd "w")  l = sgF(nd "l")  r = sgF(nd "rw")
        v = case(substring(cadr(p) 1 1)
          ("=" substring(cadr(p) 2))
          ("*" sprintf(nil "%.6g" w*l))
          ("+" sprintf(nil "%.6g" 2*(w+l)))
          ("#" sprintf(nil "%d" round(sgF(nd "Nx")*sgF(nd "Ny")*sgF(nd "m"))))
          (t cond((cadr(p) == "ringA" sprintf(nil "%.6g" 2*r*(w+l-2*r)))
                  (cadr(p) == "ringP" sprintf(nil "%.6g" 4*(w+l-2*r)))
                  ; several resistor segments: in series the lengths add up, in parallel the multiplier
                  (cadr(p) == "segL" if(sgVal(nd "SegmentConnection") == "Serial" && sgF(nd "NumberOfSegments") > 1
                                        sprintf(nil "%.10gu" l*sgF(nd "NumberOfSegments")*1e6) sgVal(nd "l")))
                  (cadr(p) == "segM" if(sgVal(nd "SegmentConnection") == "Parallel" && sgF(nd "NumberOfSegments") > 1
                                        sprintf(nil "%d" round(sgF(nd "m")*sgF(nd "NumberOfSegments"))) sgVal(nd "m")))
                  (t sgVal(nd cadr(p))))))
        when(v line = strcat(line " " car(p) "=" v)))
      artFprintf(nd~>fd~>fp "%s" strcat(line "\n")))
    t))
; --- Spectre netlister (ADE, OCEAN). Prints: name (nodes) subcircuit parameter=expression ...
procedure(sgSpP(inst n) nlGetParamStringValue(inst concat(n)))
procedure(sgSpectre(inst)
  let((nl fmt sim v seg)
    nl = nlGetNetlister(inst)  fmt = nlGetFormatter(inst)
    sim = get(get(nlGetCdf(inst) 'simInfo) 'spectre)
    nlPrintInstComments(fmt inst)
    nlPrintIndentString(nl)
    when(get_pname(get(sim 'componentName)) == "bondpad" nlPrintString(nl "// "))      ; no electrical model
    nlPrintInstName(fmt inst)
    nlPrintString(nl " (")
    foreach(n get(sim 'sgNodes)
      nlPrintString(nl if(substring(n 1 1) == "=" sgSpP(inst substring(n 2)) || "sub!" nlGetTerminalSignalName(inst n)) " "))
    nlPrintString(nl ") " get_pname(get(sim 'componentName)))
    foreach(p get(sim 'sgParams)
      seg = sgSpP(inst "NumberOfSegments")
      v = case(cadr(p)
        ("p" sgSpP(inst caddr(p)))
        ("c" caddr(p))
        ("ser" v = sgSpP(inst "l") if(seg && seg != "1" && sgSpP(inst "SegmentConnection") == "Serial" strcat("(" v ")*" seg) v))
        ("par" v = sgSpP(inst "m") || "1" if(seg && seg != "1" && sgSpP(inst "SegmentConnection") == "Parallel" strcat("(" v ")*" seg) v))
        ("area" sprintf(nil "(%s)*(%s)" sgSpP(inst "w") sgSpP(inst "l")))
        ("peri" sprintf(nil "2*((%s)+(%s))" sgSpP(inst "w") sgSpP(inst "l")))
        ("feed" case(sgSpP(inst caddr(p)) ("none" "0") ("same" "1") ("double" "2")))
        ("bool" v = get(get(nlGetCdf(inst) concat(caddr(p))) 'value) if(member(v list(t 1 "t" "1")) "1" "0")))
      when(v nlPrintString(nl " " car(p) "=" if(rexMatchp("[^A-Za-z0-9._()*+]" v) || (rexMatchp("[*+]" v) && cadr(p) == "p") strcat("(" v ")") v))))
    t))
