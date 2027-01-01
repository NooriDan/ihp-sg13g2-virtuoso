#!/bin/sh
# make lib: builds the library, then at the same time draws every test case (one PCell instance per cell), streams them out, and draws and
# netlists the schematic with every device. Two licences, or one after the other with SPECTRE_JOBS = 1.
. test/common.sh; need "$G/views.il" "make gen"
rm -rf "$W/run/build"; mkdir -p "$B/sch"
cdslib > "$B/cds.lib"; cdslib "$LIB=$B/$LIB" > "$B/sch/cds.lib"; cp "$G/si.env" "$B/sch/"
cat > "$B/go.csh" <<X
source $CADENCE_ENV; cd $B
setenv CDS_Netlisting_Mode Analog
setenv SG_GEN $G; setenv SG_LIB $B/$LIB
timeout ${TIME_LIMIT:?not set: run this with make} virtuoso -nograph -log ./build.log -replay $G/build.il < /dev/null >& build.out
grep -q $LIB cds.lib || echo 'DEFINE $LIB $B/$LIB' >> cds.lib
sh -c 'cd sch; timeout $TIME_LIMIT virtuoso -nograph -log ./sch.log -replay $G/sch.il < /dev/null > sch.out 2>&1; grep -q sgsch cds.lib || echo "DEFINE sgsch $B/sch/sgsch" >> cds.lib; si -batch -command netlist > si.out 2>&1' $TOGETHER
timeout $TIME_LIMIT virtuoso -nograph -log ./place.log -replay $G/place.il < /dev/null >& place.out
grep -q sgtest cds.lib || echo 'DEFINE sgtest $B/sgtest' >> cds.lib
strmout -library sgtest -strmFile vir.gds -view layout -layerMap $B/$LIB/$LIB.layermap -logFile strm.log -convertPin geometry -flattenPcells >& strm.out
wait
X
eda "$B/go.csh"
cp docs/use.md "$B/$LIB/README.md"
$PYTHON calibre/library.py "$B/$LIB" || exit 1
cat "$B/build.txt" "$B/sch/sch.txt"; echo "$(grep -c ' ok ' "$B/place.txt") test cells placed"; grep FAIL "$B/place.txt" | head -15; errors "$B"/*.log "$B/sch/sch.log"
[ -f "$B/$LIB/tech.db" ] && [ -s "$B/vir.gds" ] && [ -s "$B/sch/all.cdl" ] && ! grep -q FAIL "$B/place.txt" && ! grep -q 'could not be loaded' "$B"/*.log || { echo "FAIL  build"; tail -n 5 "$B"/*.out "$B/sch/sch.out"; exit 1; }
echo "PASS  build"
