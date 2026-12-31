#!/bin/sh
# make netlist: netlists the test schematics through ADE's path and compares every device with a hand-written instance
. test/common.sh; need "$B/sch/sgsch" "make lib"; R=$B/spec
rm -rf "$B/spec"; mkdir -p "$R"; cp "$B/sch/cds.lib" "$R/"; rm -rf "$B/sch/sgsch/spmore" "$B/sch/sgsch/child"
cat > "$R/go.csh" <<X
source $CADENCE_ENV; cd $R
setenv CDS_Netlisting_Mode Analog; setenv SG_GEN $G
timeout 100 virtuoso -nograph -log ./spec.log -replay $P/test/spectre.il < /dev/null >& /dev/null
X
eda "$R/go.csh"; cat "$R/spectre.txt"; errors "$R/spec.log"
$PYTHON test/spectre.py
