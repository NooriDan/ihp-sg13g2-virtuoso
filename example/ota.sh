#!/bin/bash
# make ota: draws the amplifier (Virtuoso), writes GDS and CDL, then example/ota.py checks, extracts and simulates it
. test/common.sh; need "$B/sch/cds.lib" "make lib"; R=$W/run/ota; rm -rf "$W/run/ota"; mkdir -p "$R"; cd "$R" || exit 1
eval "$($PYTHON -c 'import sys; sys.path.insert(0, "'"$P"'/gen"); from conf import load; c = load("ota")["cell"]; print("L=%s; C=%s" % (c["library"], c["name"]))')"
cdslib "$LIB=$B/$LIB" "$L=$R/$L" > cds.lib; mkdir -p "$R/$L"; rmdir "$R/$L"; sed "/DEFINE $L /d" cds.lib > c && mv c cds.lib
{ cat "$G/si.env"; printf 'simLibName = "%s"\nsimCellName = "%s"\nhnlNetlistFileName = "ota.cdl"\nsimReNetlistAll = '"'"'t\n' "$L" "$C"; } > si.env
cat > go.csh <<X
source $CADENCE_ENV
cd $R
setenv SG_EX $R; setenv SG_PORT $P; setenv SG_GEN $G; setenv CDS_Netlisting_Mode Analog
timeout 100 virtuoso -nograph -log ./v.log -replay $P/example/ota.il < /dev/null >& /dev/null
grep -q $L cds.lib || echo "DEFINE $L $R/$L" >> cds.lib
si -batch -command netlist >& si.out
strmout -library $L -topCell $C -view layout -strmFile ota.gds -layerMap $B/$LIB/$LIB.layermap -logFile strm.log -convertPin geometry -flattenPcells >& strm.out
X
eda "$R/go.csh"; cat ota.txt; errors v.log; [ -s ota.gds ] && [ -s ota.cdl ] || { tail -5 si.out strm.out; echo "FAIL  drawing the OTA"; exit 1; }
[ -n "$DRAW_ONLY" ] || $PYTHON "$P/example/ota.py"
