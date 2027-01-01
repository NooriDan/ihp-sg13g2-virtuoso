#!/bin/sh
# make install: copies the libraries of cells that are built beside SG13G2 into $WORK/release, and opens the copies from an empty folder
. test/common.sh; R=$W/run/cells/installed; need "$W/release/$LIB/tech.db" "make install"; set --
for l in $CELL_LIBS; do [ ! -d "$W/run/cells/$l" ] || set -- "$@" "$l"; done
[ $# -gt 0 ] || { echo "no libraries of cells: they are optional (make cells)"; exit 0; }
rm -rf "$R"; mkdir -p "$R"; cdslib "$LIB=$W/release/$LIB" > "$R/cds.lib"
for l in "$@"; do
 [ -e "$W/run/cells/.$l" ] || { echo "FAIL  $l is not completely built (make cells)"; exit 1; }
 rm -rf "${W:?}/release/$l"; cp -rp "$W/run/cells/$l" "$W/release/$l"; find "$W/release/$l" -name '*.cdslck*' -delete; echo "DEFINE $l $W/release/$l" >> "$R/cds.lib"; done
printf 'source %s\ncd %s\nsetenv SG_GEN %s; setenv SGC_LIBS "%s"\ntimeout %s virtuoso -nograph -log ./cells.log -replay %s/cells/installed.il < /dev/null >& /dev/null\n' "$CADENCE_ENV" "$R" "$G" "$*" "$TIME_LIMIT" "$P" > "$R/go.csh"
eda "$R/go.csh"; cut -c1-400 "$R/cells.txt"; errors "$R/cells.log"
[ "$(grep -c '^PASS' "$R/cells.txt")" = $# ] && ! grep -q 'Error\*' "$R/cells.log" || { echo "FAIL  installed libraries of cells"; exit 1; }
