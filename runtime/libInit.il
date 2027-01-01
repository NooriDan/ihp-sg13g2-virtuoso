; Loaded by Virtuoso (and strmout, spectre netlisting...) when the library is opened: the PCell runtime.
let((dir)
  dir = strcat(ddGetObj("@LIBRARY@")~>readPath "/pcell/")
  foreach(f list("settings.il" "cni.ils" "techdata.ils" "viastack.ils" "pycells.ils") load(strcat(dir f)))
  when(isFile(strcat(dir "callbacks.il")) load(strcat(dir "callbacks.il")))
)
; the display packets (colours) of the layers, for a project folder without a display.drf of its own; packets that are there stay
let((f)
  f = strcat(ddGetObj(sgConf->library)~>readPath "/display.drf")
  when(isFile(f) && isCallable('drGetPacketList) && !member("Metal1_drawing" car(errset(drGetPacketList("display"))))
    unless(errset(drLoadDrf(f)) warn("%s: display.drf could not be loaded: %L\n" sgConf->library errset.errset))))
; the folder of this library for the paths in test benches: $SG13G2_DIR/models/...
unless(getShellEnvVar("SG13G2_DIR") setShellEnvVar(strcat("SG13G2_DIR=" ddGetObj(sgConf->library)~>readPath)))
; ADE: the models of this library, first section (typical corner), unless the user chose others
let((f)
  f = strcat(ddGetObj(sgConf->library)~>readPath "/" sgConf->modelFile)
  when(isFile(f) && isCallable('envSetVal)
    errset(when(envGetVal("spectre.envOpts" "modelFiles") == "" envSetVal("spectre.envOpts" "modelFiles" 'string strcat(f ";" car(sgConf->sections)))))))
; the menu, only where there are windows
let((f) f = strcat(ddGetObj(sgConf->library)~>readPath "/pcell/menu.ils")
  when(isFile(f) && isCallable('hiGetCIWindow) && errset(windowp(hiGetCIWindow())) && hiGetCIWindow()
    unless(errset(progn(load(f) sgmInstall())) warn("%s: the menu could not be loaded: %L\n" sgConf->library errset.errset))))
