#!/bin/sh
# make install: copies the tested library to $WORK/release and checks that copy from an empty folder. Close every session that has it open first.
. test/common.sh; need "$B/$LIB/tech.db" "make lib"; need "$B/$LIB/models/ahdl" "make ahdl"; R=$W/run/lib
rm -rf "$W/release/$LIB" "$W/run/lib"; mkdir -p "$W/release" "$R"      # the release folder itself stays: it may be a workspace of a version control system
cp -rp "$B/$LIB" "$W/release/$LIB"; find "$W/release" -name '*.cdslck*' -delete; find "$W/release/$LIB/calibre" \( -name '*.pyc' -o -name '.cgi*' \) -delete; rmdir "$W/release/$LIB/calibre/__pycache__" 2> /dev/null
cp "$IHP/LICENSE" "$W/release/$LIB/LICENSE"; cp docs/use.md "$W/release/$LIB/README.md"
cp NOTICE "$W/release/$LIB/"; mkdir -p "$W/release/$LIB/LICENSES"; cp LICENSES/* "$W/release/$LIB/LICENSES/"; cp LICENSE "$W/release/$LIB/LICENSES/MIT.txt"
cdslib "$LIB=$W/release/$LIB" > "$R/cds.lib"
printf 'source %s\ncd %s\nsetenv SG_GEN %s\ntimeout 100 virtuoso -nograph -log ./lib.log -replay %s/test/lib.il < /dev/null >& /dev/null\n' "$CADENCE_ENV" "$R" "$G" "$P" > "$R/go.csh"
eda "$R/go.csh"; cat "$R/lib.txt"; errors "$R/lib.log"; du -sh "$W/release/$LIB"
grep -q '^pcell box' "$R/lib.txt" && grep -q 'without packet 0' "$R/lib.txt" && grep -q 'display.drf 0' "$R/lib.txt" && ! grep -q 'FAIL' "$R/lib.txt" && ! grep -q 'Error\*' "$R/lib.log" && echo "PASS  installed library" || { echo "FAIL  installed library"; exit 1; }
