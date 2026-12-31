#!/bin/sh
# make layout: the same cases drawn by IHP's PyCells in KLayout, then compared layer by layer
. test/common.sh; need "$B/vir.gds" "make lib"
export KLAYOUT=1 KLAYOUT_HOME=$W/klhome QT_QPA_PLATFORM=offscreen; K=${KLAYOUT_BIN:-klayout}
"$K" -b -r test/ref_klayout.py -rd up="$IHP" -rd mode=gds -rd cases="$G/cases.json" -rd out="$B/ref.gds" > "$B/ref.log" 2>&1 || { tail -5 "$B/ref.log"; exit 1; }
"$K" -b -r test/xor.py -rd a="$B/ref.gds" -rd b="$B/vir.gds" -rd cases="$G/cases.json" -rd out="$B/xor.json" > "$B/xor.log" 2>&1
cat "$B/xor.log"; grep -q "^PASS" "$B/xor.log"
