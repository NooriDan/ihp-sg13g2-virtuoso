; Helpers of views.il: draw a symbol, make a CDF.
procedure(sgSymbol(cell pins shapes nLab prefix)
  let((cv net fig bb dev solid x y term (text sgConf->symbolText))
    cv = dbOpenCellViewByType(sgConf->library cell "symbol" "schematicSymbol" "w")
    dev = '("device" "drawing")  solid = '("device" "drawing2")
    foreach(s shapes
      case(car(s)
        (line dbCreateLine(cv dev caddr(s)))
        (rect dbCreateRect(cv dev caddr(s)))
        (poly dbCreatePolygon(cv if(cadr(s) solid dev) caddr(s)))
        (arc let(((c car(caddr(s))) (r cadr(caddr(s))) (a caddr(caddr(s))) (w cadddr(caddr(s))) box k)
           k = 3.141592653589793/180.0
           box = list(car(c)-r:cadr(c)-r car(c)+r:cadr(c)+r)
           if(abs(w) >= 360 dbCreateEllipse(cv dev box)
             let((pts) for(i 0 12 pts = cons(car(c)+r*cos((a+w*i/12.0)*k):cadr(c)+r*sin((a+w*i/12.0)*k) pts))
               dbCreateLine(cv dev pts)))))))
    foreach(p pins
      x = car(cadr(p))  y = cadr(cadr(p))
      fig = dbCreateRect(cv '("pin" "drawing") list(x-0.0125:y-0.0125 x+0.0125:y+0.0125))
      net = dbCreateNet(cv car(p))
      term = dbCreateTerm(net car(p) caddr(p))
      dbCreatePin(net fig))
    bb = cv~>bBox
    dbCreateRect(cv '("instance" "drawing") bb)                 ; before the labels, whose text is wider
    foreach(p pins x = car(cadr(p))  y = cadr(cadr(p))
      schCreateSymbolLabel(cv x+0.02:y+0.02 "analog pin annotate" sprintf(nil "cdsTerm(\"%s\")" car(p)) "lowerLeft" "R0" "stick" text->terminal "ILLabel"))
    ; to the right of the symbol: the name above its upper edge, the parameters below that, one to a line
    x = caadr(bb)+text->distance  y = cadadr(bb)+text->clear
    schCreateSymbolLabel(cv x:y "analog instance label" "cdsName()" "lowerLeft" "R0" "stick" text->name "ILLabel")
    for(i 1 nLab
      y = y-text->line
      ; a wire can leave a pin at the right edge: no text on it. From the top pin down, so that one step below a pin can meet the next one
      foreach(p sort(copy(pins) lambda((a b) cadr(cadr(a)) > cadr(cadr(b))))
        when(car(cadr(p)) > caadr(bb)-0.02 && y < cadr(cadr(p))+text->clear && y+text->parameter > cadr(cadr(p))-text->clear
          y = cadr(cadr(p))-text->clear-text->parameter))
      schCreateSymbolLabel(cv x:y "analog device annotate" sprintf(nil "cdsParam(%d)" i) "lowerLeft" "R0" "stick" text->parameter "ILLabel"))
    dbReplaceProp(cv "instNamePrefix" "string" prefix)
    dbSave(cv)
    dbCopyCellView(cv sgConf->library cell "spectre" nil nil t)      ; stop view of the Spectre netlister
    dbCopyCellView(cv sgConf->library cell "auCdl" nil nil t)        ; stop view of the CDL netlister
    dbClose(cv) t))
procedure(sgCdf(cell params sim sp labels)
  let((id cdf i tm)
    id = ddGetObj(sgConf->library cell)
    when(cdf = cdfGetBaseCellCDF(id) cdfDeleteCDF(cdf))
    cdf = cdfCreateBaseCellCDF(id)
    foreach(p params
      let(((n car(p)) (ty nth(1 p)) (d nth(2 p)) (de nth(3 p)) (ch nth(4 p)) (u nth(5 p)) (num nth(6 p)) (cb sprintf(nil "sgCB(\"%s\")" car(p))))
        case(ty
          ("cyclic" cdfCreateParam(cdf ?name n ?prompt de ?type "cyclic" ?choices ch ?defValue d ?storeDefault "yes" ?callback cb))
          ("boolean" cdfCreateParam(cdf ?name n ?prompt de ?type "boolean" ?defValue d ?storeDefault "yes" ?callback cb))
          ("int" cdfCreateParam(cdf ?name n ?prompt de ?type "int" ?defValue d ?storeDefault "yes" ?callback cb))
          (t if(num
               if(u=="" cdfCreateParam(cdf ?name n ?prompt de ?type "string" ?defValue d ?storeDefault "yes" ?parseAsNumber "yes" ?parseAsCEL "yes" ?callback cb)
                 cdfCreateParam(cdf ?name n ?prompt de ?type "string" ?defValue d ?storeDefault "yes" ?units u ?parseAsNumber "yes" ?parseAsCEL "yes" ?callback cb))
               cdfCreateParam(cdf ?name n ?prompt de ?type "string" ?defValue d ?storeDefault "yes" ?callback cb))))))
    when(sp
      i = 0  tm = nil
      foreach(n cadr(sp) i = i+1 when(substring(n 1 1) != "=" tm = append(tm list(concat(n) concat(":" i)))))
      cdf~>simInfo = list(nil 'spectre list(nil
        'netlistProcedure 'sgSpectre 'otherParameters nil 'instParameters nil 'componentName concat(car(sp)) 'namePrefix ""
        'termOrder setof(x cadr(sp) substring(x 1 1) != "=") 'termMapping cons(nil tm) 'propMapping nil 'sgNodes cadr(sp) 'sgParams caddr(sp))))
    when(sim
      cdf~>simInfo = append(cdf~>simInfo || list(nil) list('auCdl list(nil
        'netlistProcedure 'sgCdlPrim 'namePrefix car(sim) 'termOrder setof(x cadr(sim) substring(x 1 1) != "=") 'instParameters nil
        'componentName 'sgdev 'modelName caddr(sim) 'sgNodes cadr(sim) 'sgParams cadddr(sim)))))
    cdf~>paramLabelSet = labels  cdf~>paramDisplayMode = "parameter"  cdf~>paramEvaluate = "t nil nil nil nil"  cdf~>paramSimType = "DC"
    cdf~>termDisplayMode = "none"  cdf~>instDisplayMode = "instName"  cdf~>instNameType = "schematic"  cdf~>netNameType = "schematic"
    cdfSaveCDF(cdf)))
