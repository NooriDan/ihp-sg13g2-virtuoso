; make ota: the ADE Assembler set-ups (view maestro) of the test benches, from [[benches]] of config/ota.toml, run at the corners of [bench].
; benches.txt: bench, output, corner, value
; Each view is copied to saved_<bench> before its run, and ota.sh puts the copy back, so that it holds the set-up only: no results, no history.
load(strcat(getShellEnvVar("SG_GEN") "/settings.il")) load("./ota_conf.il")
otModels = strcat("$SG13G2_DIR/" sgConf->modelFile)                         ; a variable, so that the cell works wherever the library lies
procedure(otMaestro(b)
  let((s sdb m (lib otConf->cell->library) (n b->name))
    s = maeOpenSetup(lib n "maestro" ?application "Assembler")
    maeCreateTest(n ?lib lib ?cell n ?view "schematic" ?simulator "spectre")
    maeSetEnvOption(n ?options list(list("modelFiles" list(list(otModels car(car(otConf->corners)))))))
    maeSetSimOption(n ?options otConf->options)
    foreach(a b->analyses maeSetAnalysis(n car(a) ?enable t ?options cadr(a)))
    foreach(v otConf->variables maeSetVar(car(v) cadr(v)))
    foreach(o b->outputs
      maeAddOutput(car(o) n ?outputType "point" ?expr cadr(o))
      case(car(caddr(o)) ("range" maeSetSpec(car(o) n ?range cdr(caddr(o)))) ("lt" maeSetSpec(car(o) n ?lt cadr(caddr(o)))) ("gt" maeSetSpec(car(o) n ?gt cadr(caddr(o))))))
    sdb = axlGetMainSetupDB(s)
    foreach(c otConf->corners
      maeSetCorner(car(c))
      maeSetVar("temperature" sprintf(nil "%d" cadr(c)) ?typeName "corner" ?typeValue list(car(c)))
      m = axlPutModel(axlGetCorner(sdb car(c)) cadr(parseString(sgConf->modelFile "/")))
      axlSetModelFile(m otModels) axlSetModelSection(m car(c)) axlSetEnabled(m t))
    axlSetNominalCornerEnabled(sdb 0)
    maeSaveSetup() s))
let((log out h s ot)
  log = outfile("./benches.log.txt") out = outfile("./benches.txt")
  envSetVal("asimenv.startup" "projectDir" 'string getWorkingDir())
  foreach(b otConf->benches  ot = sprintf(nil "%s/%s/maestro" ddGetObj(otConf->cell->library)~>readPath b->name)
    fprintf(log "set-up %L\n" errset(s = otMaestro(b) t)) fprintf(log "%L\n" errset.errset) maeCloseSession(?session s ?forceClose t)
    sh(sprintf(nil "rm -rf saved_%s; cp -r %s saved_%s" b->name ot b->name))
    s = maeOpenSetup(otConf->cell->library b->name "maestro" ?mode "a")       ; the run is that of the view as it is saved
    h = maeRunSimulation(?waitUntilDone t)
    fprintf(log "history %L\n" h) fprintf(log "messages %L\n" errset(maeGetSimulationMessages(?msgType "ERROR") t))
    errset(maeOpenResults(?history h) t)
    foreach(o b->outputs foreach(c otConf->corners
      fprintf(out "%s\t%s\t%s\t%L\n" b->name car(o) car(c) car(errset(maeGetOutputValue(car(o) b->name ?cornerName car(c)))))))
    errset(maeCloseResults()) errset(maeCloseSession(?session s ?forceClose t)))
  close(out) close(log))
exit()
