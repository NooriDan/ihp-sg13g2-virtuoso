; Checks on installed copies of the libraries of cells, opened from a fresh cds.lib: technology, every view opens, every cell placed in it is found.
load(strcat(getShellEnvVar("SG_GEN") "/settings.il"))
let((log lib bad n cv) log = outfile("./cells.txt") techGetTechFile(ddGetObj(sgConf->library))
  foreach(l parseString(getShellEnvVar("SGC_LIBS") " ") lib = ddGetObj(l) bad = nil n = 0
    unless(techGetTechFile(lib)~>libName == sgConf->library bad = list("technology"))
    foreach(c lib~>cells foreach(v '("symbol" "schematic" "layout" "abstract")
      when(ddGetObj(l c~>name v) cv = dbOpenCellViewByType(l c~>name v nil "r") n = n+1
        cond((!cv bad = cons(strcat(c~>name "/" v) bad)) (exists(h cv~>instHeaders !h~>master) bad = cons(strcat(c~>name "/" v " places a cell that is missing") bad))) when(cv dbClose(cv)))))
    fprintf(log "%s  installed library %s: %d cells, %d views open%s\n" if(bad "FAIL" "PASS") l length(lib~>cells) n if(bad sprintf(nil ", not right: %L" bad) "")))
  close(log))
exit()
