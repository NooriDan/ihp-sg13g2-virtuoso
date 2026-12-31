; The ADE Assembler set-up of the ring oscillator, from exConf (config/example.toml): transient, PSS and phase noise, outputs with
; specifications, and the PVT points: every section of the model file x temperature x supply.
procedure(exMaestro()
  let((s sdb m f (lib exConf->ring->library) (cell exConf->ring->cell) (file cadr(parseString(sgConf->modelFile "/"))))
    s = maeOpenSetup(lib cell "maestro" ?application "Assembler")
    maeCreateTest("ring" ?lib lib ?cell cell ?view "schematic" ?simulator "spectre")
    foreach(a '("tran" "pss" "pnoise") maeSetAnalysis("ring" a ?enable t ?options get(exConf->analysis concat(a))))
    foreach(v exConf->variables maeSetVar(car(v) cadr(v)))
    foreach(o exConf->outputs
      maeAddOutput(car(o) "ring" ?outputType "point" ?expr cadr(o))
      case(car(caddr(o)) ("range" maeSetSpec(car(o) "ring" ?range cdr(caddr(o)))) ("lt" maeSetSpec(car(o) "ring" ?lt cadr(caddr(o))))))
    sdb = axlGetMainSetupDB(s)
    f = strcat(ddGetObj(sgConf->library)~>readPath "/" sgConf->modelFile)
    foreach(c sgConf->sections
      maeSetCorner(c)
      maeSetVar("temperature" exConf->pvt->temperature ?typeName "corner" ?typeValue list(c))
      maeSetVar("vdd" exConf->pvt->vdd ?typeName "corner" ?typeValue list(c))
      m = axlPutModel(axlGetCorner(sdb c) file)  axlSetModelFile(m f)  axlSetModelSection(m c)  axlSetEnabled(m t))
    maeSaveSetup()
    s))
procedure(exCorners(on) foreach(c sgConf->sections maeSetCorner(c ?enabled on)))
