#!/bin/sh
# make cells-stdcell, cells-io, cells-sram: builds one library, $1, from IHP's files: layouts through stream in, the other views with SKILL
. test/common.sh; need "$B/$LIB/tech.db" "make lib"; L=$1; D=$G/cells/$L; R=$W/run/cells; S=$(date +%s)
mkdir -p "$D" "$R"; rm -rf "${R:?}/$L" "$D/build.txt" "$R/.$L"; rm -f "$D"/*.out "$D/cells.gds" "$D/names.json"
QT_QPA_PLATFORM=offscreen KLAYOUT_HOME=$W/klhome "$KLAYOUT_BIN" -b -r cells/merge.py -rd library="$L" -rd out="$D" && [ -s "$D/cells.gds" ] && [ -s "$D/names.json" ] || { echo "FAIL  $L: layouts"; exit 1; }
$PYTHON cells/generate.py "$L" "$D" || { echo "FAIL  $L: data"; exit 1; }
cellslib > "$D/cds.lib"
cat > "$D/go.csh" <<X
source $CADENCE_ENV; cd $D
setenv SG_GEN $G; setenv SGC_LIB $L; setenv SGC_DIR $D; setenv CDS_Netlisting_Mode Analog
cd $R; cp $D/cds.lib .
strmin -library $L -strmFile $D/cells.gds -attachTechFileOfLib $LIB -layerMap $B/$LIB/$LIB.layermap -logFile $D/strmin.log -maxCellsInTargetLib 20000 >& $D/strmin.out
cd $D; grep -q "DEFINE $L " cds.lib || echo "DEFINE $L $R/$L" >> cds.lib
timeout $TIME_LIMIT virtuoso -nograph -log ./build.log -replay $P/cells/build.il < /dev/null >& build.out
X
eda "$D/go.csh"
# files with a dot or a dash in the name: the Library Manager lists every other file and folder of a library as a cell
cp -r "$D/views/." "$R/$L/"; cp -r "$D/ihp-files" "$R/$L/"; cp "$IHP/LICENSE" "$R/$L/LICENSE.txt"; cp NOTICE "$R/$L/NOTICE.txt"; cp docs/cells.md "$R/$L/README.md" 2> /dev/null
find "$R/$L" -name '*.cdslck*' -delete
grep -v '^pins\|^check' "$D/build.txt"; grep -c '^check' "$D/build.txt" | sed 's/$/ schematics with warnings when checked/'; errors "$D/build.log"; grep -i 'error\|completed' "$D/strmin.log" | tail -3
echo "$L: $(du -sh "$R/$L" | cut -f1), $(( $(date +%s) - S )) s"
grep -q '^views symbol' "$D/build.txt" && ! grep -q '^FAIL' "$D/build.txt" && ! grep -q 'Error\*' "$D/build.log" && echo "PASS  $L built" || { echo "FAIL  $L built"; tail -n 5 "$D"/*.out; exit 1; }
