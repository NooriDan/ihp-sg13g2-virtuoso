; One top cell per case, holding one PCell instance with the case's parameters (so the parameter binding is tested too).
load(strcat(getShellEnvVar("SG_GEN") "/settings.il")) load(strcat(getShellEnvVar("SG_GEN") "/cases.il"))
let((out cv m lib log inst b la x y)
  log = outfile("./place.txt")
  ddGetObj(sgConf->library)~>name
  lib = dbCreateLib("sgtest" strcat(getWorkingDir() "/sgtest"))
  techBindTechFile(lib sgConf->library)
  foreach(c sgCases
  when(ddGetObj(sgConf->library cadr(c) "layout")               ; symbol-only cells are for sch.il
    cv = dbOpenCellViewByType("sgtest" car(c) "layout" "maskLayout" "w")
    m = dbOpenCellViewByType(sgConf->library cadr(c) "layout" nil "r")
    out = errset(dbCreateParamInst(cv m "I0" '(0 0) "R0" 1 caddr(c)))
    let((inst sm e)
      inst = car(cv~>instances)  sm = inst~>master
      e = when(sm car(setof(x sm~>prop member(x~>name list("pcellEvalFailed" "pcellErrorMsg")))))
      fprintf(log "%s %s %L %L\n" car(c) if(sm && !e "ok" "FAIL") length(sm~>shapes) e~>value || errset.errset)
      ; terminals, for the LVS and pin check
      fprintf(log "  terms %L\n" sort(sm~>terminals~>name nil)))
    dbSave(cv) dbClose(cv)
    ; second cell for the terminal test: the default device, each terminal labelled with its name on the layer the LVS deck reads
    when(rexMatchp("__0$" car(c))
      cv = dbOpenCellViewByType("sgtest" strcat(car(c) "_pins") "layout" "maskLayout" "w")
      m = dbOpenCellViewByType(sgConf->library cadr(c) "layout" nil "r")
      inst = dbCreateParamInst(cv m "I0" '(0 0) "R0" 1 caddr(c))
      foreach(tm inst~>master~>terminals foreach(pn tm~>pins
        b = pn~>fig~>bBox  la = pn~>fig~>layerName  x = (caar(b)+caadr(b))/2  y = (cadar(b)+cadadr(b))/2
        case(la
          ("GatPoly"                                    ; the deck has no poly label: contact the gate end first
            y = cadadr(b)-0.05
            foreach(k '("Cont" "Metal1") dbCreateRect(cv list(k "drawing") list(x-0.03:y-0.03 x+0.03:y+0.03)))
            la = "Metal1")
          ("Activ" la = "NWell"))
        when(member(la '("Metal1" "Metal2" "Metal3" "Metal4" "Metal5" "TopMetal1" "TopMetal2" "NWell"))
          dbCreateLabel(cv list(la "text") x:y tm~>name "centerCenter" "R0" "roman" 0.05))))
      ; the ESD cells have no terminals; the original prints VDD, PAD and VSS as text: label every metal below that text
      when(null(inst~>master~>terminals)
        foreach(sh setof(z inst~>master~>shapes z~>objType == "label" && member(z~>theLabel '("VDD" "PAD" "VSS")))
          foreach(k '("Metal1" "Metal2" "Metal3" "Metal4" "Metal5" "TopMetal1" "TopMetal2")
            dbCreateLabel(cv list(k "text") sh~>xy sh~>theLabel "centerCenter" "R0" "roman" 0.05))))
      dbSave(cv) dbClose(cv))))
  close(log))
exit()
