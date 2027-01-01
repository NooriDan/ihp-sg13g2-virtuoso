; The netlist for Spectre of the schematic with every cell (cells/export.il), written the way ADE does it: ./all/spectre/schematic/netlist/input.scs
let((log) log = outfile("./spectre.txt")
  techGetTechFile(ddGetObj(getShellEnvVar("SGC_KIT")))
  simulator('spectre) envSetVal("asimenv.startup" "projectDir" 'string getWorkingDir()) simulator('spectre) resultsDir(strcat(getWorkingDir() "/all/spectre/schematic"))
  design("sgcheck" "all" "schematic") analysis('dc ?saveOppoint t)
  fprintf(log "netlist %L\n" errset(createNetlist(?recreateAll t ?display nil) t)) fprintf(log "err %L\n" errset.errset) close(log))
exit()
