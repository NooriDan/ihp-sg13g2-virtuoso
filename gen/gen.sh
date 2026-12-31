#!/bin/sh
# make gen: everything that is generated from the IHP Open PDK, into $WORK/gen
set -e
: "${WORK:?run this through make}"; G=$WORK/gen
rm -rf "$G/models" "$G/klayout" "$G/doc"; mkdir -p "$G/models"
$PYTHON gen/py2skill.py "$IHP" "$G/pycells.ils" | tail -1
$PYTHON gen/models.py "$IHP" "$G/models"
cp runtime/*.i* gen/*.il test/place.il test/sch.il test/si.env "$G/"
for g in tech views settings; do $PYTHON gen/$g.py "$IHP" "$WORK/params.json" "$G"; done
$PYTHON test/cases.py "$WORK/params.json" "$G" $CELLS
