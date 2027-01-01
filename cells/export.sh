#!/bin/sh
# for the checks of a library, $1: its layouts as GDS, its schematics as CDL, and the pins of its views; in $WORK/run/cells/check/<library>
. test/common.sh; L=$1; D=$W/run/cells/check/$L; need "$W/run/cells/$L" "make cells"
rm -rf "$W/run/cells/check/$L"; mkdir -p "$D"; cellslib > "$D/cds.lib"
$PYTHON -c 'import json, sys; print(*json.load(open(sys.argv[1]))["tops"], sep="\n")' "$G/cells/$L/cells.json" > "$D/list"
sed 's/^simLibName.*/simLibName = "sgcheck"/; s/^simCellName.*/simCellName = "all"/' "$G/si.env" > "$D/si.env"
cat > "$D/go.csh" <<X
source $CADENCE_ENV; cd $D
setenv SGC_LIB $L; setenv SGC_LIST $D/list; setenv CDS_Netlisting_Mode Analog
timeout $TIME_LIMIT virtuoso -nograph -log ./export.log -replay $P/cells/export.il < /dev/null >& export.out
grep -q sgcheck cds.lib || echo 'DEFINE sgcheck $D/sgcheck' >> cds.lib
si -batch -command netlist >& si.out
strmout -library $L -strmFile vir.gds -view layout -layerMap $B/$LIB/$LIB.layermap -logFile strm.log -convertPin geometry >& strm.out
X
eda "$D/go.csh"; errors "$D/export.log"
[ -s "$D/all.cdl" ] && [ -s "$D/vir.gds" ] && [ -s "$D/views.txt" ] && ! grep -q 'Error\*' "$D/export.log" && echo "PASS  $L exported" || { echo "FAIL  $L exported"; tail -n 5 "$D"/*.out; exit 1; }
