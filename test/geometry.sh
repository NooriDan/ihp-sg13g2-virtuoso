#!/bin/sh
# make geometry: the numbers and the geometry of the PCell runtime (runtime/cni.ils) against values worked out by hand
. test/common.sh; R=$W/run/geometry; rm -rf "$R"; mkdir -p "$R"; cdslib > "$R/cds.lib"
printf 'source %s\ncd %s\nsetenv SG_PORT %s\ntimeout 100 virtuoso -nograph -log ./geometry.log -replay %s/test/geometry.il < /dev/null >& /dev/null\n' "$CADENCE_ENV" "$R" "$P" "$P" > "$R/go.csh"
eda "$R/go.csh"; cat "$R/geometry.txt"; errors "$R/geometry.log"
grep -q '^PASS  geometry: ' "$R/geometry.txt" && ! grep -q '^FAIL' "$R/geometry.txt" && ! grep -q 'Error\*' "$R/geometry.log" || { echo "FAIL  geometry"; exit 1; }
