#!/bin/sh
# make cells-sim: the netlists for Spectre of all three libraries, then the simulation
. test/common.sh
for L in $CELL_LIBS; do
 D=$W/run/cells/check/$L; need "$D/all.cdl" "make cells-check"; rm -rf "$D/all"
 printf 'source %s\ncd %s\nsetenv SGC_KIT %s; setenv CDS_Netlisting_Mode Analog\ntimeout %s virtuoso -nograph -log ./spectre.log -replay %s/cells/spectre.il < /dev/null >& spectre.out\n' "$CADENCE_ENV" "$D" "$LIB" "$TIME_LIMIT" "$P" > "$D/spectre.csh"
 eda "$D/spectre.csh"; cat "$D/spectre.txt"; errors "$D/spectre.log"
done
$PYTHON cells/sim.py
