#!/bin/sh
# make sim: writes the same circuits for ngspice (one per device and run) and Spectre, runs both side by side, compares
. test/common.sh; R=$W/run/sim
rm -rf "$W/run/sim/ng" "$W/run/sim/sp"; mkdir -p "$R/ng" "$R/sp" "$R/va"; cp -r "$G/models" "$R/sp/models"
$PYTHON sim/compare.py gen "$IHP" "$W/osdi" "$R" || exit 1
cat > "$R/go.csh" <<X
source $CADENCE_ENV; cd $R/sp
set go = "timeout 600 spectre -64 +mt=$SPECTRE_THREADS -ahdlshipdbdir=../va -ahdlshipdbmode=create_or_update {}.scs -raw {}.raw -format nutascii =log {}.log"
# the first run alone, so that the Verilog-A is compiled once into ../va
head -1 list | xargs '-I{}' sh -c "\$go" > /dev/null
tail -n +2 list | xargs -P $SPECTRE_JOBS '-I{}' sh -c "\$go" > /dev/null
X
( cd "$R/ng" && ls | grep cir$ | sed 's/.cir$//' | HOME=$R/ng xargs -P "$NG_JOBS" -I{} sh -c 'timeout 60 '"$NGSPICE"' -b {}.cir > {}.log 2>&1' ) &
( cd "$R/sp" && ls *.scs | sed 's/.scs$//' > list && eda "$R/go.csh" ) &
wait
grep -hE 'ERROR|FATAL' "$R"/sp/*.log | sort | uniq -c | sort -rn | cut -c1-230 | head -12; grep -hE "completes" "$R"/sp/*.log
find "$R/ng" -name '*.log' -exec grep -hiE 'error|unknown|unrecogn' {} + | sort | uniq -c | sort -rn | cut -c1-200 | head -8
$PYTHON sim/compare.py cmp "$R"
