; For the checks: a schematic with every cell of a library (to netlist it), and the pins and sizes of its views as they are in Virtuoso.
; Environment: SGC_LIB = the library, SGC_LIST = file with the names of its cells
let((lib cv m x log p c bb (k 0) o)
  lib = getShellEnvVar("SGC_LIB") log = outfile("./views.txt") p = infile(getShellEnvVar("SGC_LIST"))
  dbCreateLib("sgcheck" strcat(getWorkingDir() "/sgcheck")) cv = dbOpenCellViewByType("sgcheck" "all" "schematic" "schematic" "w") x = 0.0
  while(gets(c p) c = car(parseString(c "\n"))
    when(m = dbOpenCellViewByType(lib c "symbol" nil "r") dbCreateInst(cv m sprintf(nil "I%d" k) x:0 "R0") k = k+1 x = x+8.0)
    foreach(v '("symbol" "schematic" "layout" "abstract")
      when(ddGetObj(lib c v) && (o = dbOpenCellViewByType(lib c v nil "r"))
        bb = if(o~>prBoundary o~>prBoundary~>bBox o~>bBox)
        fprintf(log "view %s %s %g %g %g %g %s\n" c v caar(bb) cadar(bb) caadr(bb) cadadr(bb) o~>cellType || "-")
        when(v == "layout" fprintf(log "extent %s %g %g %g %g\n" c caar(o~>bBox) cadar(o~>bBox) caadr(o~>bBox) cadadr(o~>bBox)))
        foreach(tm o~>terminals fprintf(log "pin %s %s %s %s" c v tm~>name tm~>direction)
          when(member(v '("layout" "abstract")) foreach(q tm~>pins when(q~>fig fprintf(log " %s:%g:%g:%g:%g" car(q~>fig~>lpp) caar(q~>fig~>bBox) cadar(q~>fig~>bBox) caadr(q~>fig~>bBox) cadadr(q~>fig~>bBox)))))
          fprintf(log "\n"))
        dbClose(o)))
    when(ddGetObj(lib c "functional") fprintf(log "view %s functional 0 0 0 0 -\n" c)))
  fprintf(log "check %L\n" schCheck(cv)) dbSave(cv) dbClose(cv) close(log))
exit()
