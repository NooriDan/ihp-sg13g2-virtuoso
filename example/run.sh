#!/bin/bash
# make example: builds and runs the example in ADE Assembler, each run (RUNS: nominal pvt mc) in a folder and a session of its own
. test/common.sh; need "$B/sch/cds.lib" "make lib"
for r in ${RUNS:=nominal pvt mc}; do
 ( R=$W/run/ex_$r; rm -rf "$W/run/ex_$r"; mkdir -p "$R"; cd "$R" || exit; cdslib "$LIB=$B/$LIB" > cds.lib
   cat > go.csh <<X
source $CADENCE_ENV
cd $R
setenv SG_EX $R; setenv SG_RUN $r; setenv SG_PORT $P; setenv SG_GEN $G
setenv CDS_Netlisting_Mode Analog
setenv SPECTRE_JOBS ${SPECTRE_JOBS:?not set: run this with make}
setenv SPECTRE_DEFAULTS "-ahdlshipdbdir=$W/run/sim/va"
timeout ${TIME_LIMIT:?not set: run this with make} virtuoso -nograph -log ./v.log -replay $P/example/run.il < /dev/null >& v.out
X
   S=$(date +%s); eda "$R/go.csh"; echo "== $r, $(( $(date +%s)-S )) s"; cat $r.txt; errors v.log ) > "$W/run/ex_$r.out" 2>&1 &
 [ "$TOGETHER" ] || wait                                            # SPECTRE_JOBS = 1: one session after the other
done; wait
bad=0; for r in $RUNS; do cat "$W/run/ex_$r.out"; [ -s "$W/run/ex_$r/$r.csv" ] || { echo "no result: $r"; bad=1; }; done
[ $bad = 0 ] && echo "PASS  example" || { echo "FAIL  example"; exit 1; }
