#!/bin/bash
# make ota: the amplifier of config/ota.toml. Steps (OTA): sheets = symbol, schematic, test benches, netlists; layout = layout, GDS;
# benches = the ADE Assembler set-ups and their results; check = example/ota.py checks, extracts and simulates
. test/common.sh; need "$B/sch/cds.lib" "make lib"; R=$W/run/ota; : "${OTA:=sheets layout benches check}"
has() { case " $OTA " in *" $1 "*) true;; *) false;; esac; }
if has sheets; then rm -rf "$W/run/ota"; mkdir -p "$R"; fi; need "$R" "make ota OTA=sheets"
$PYTHON example/ota_table.py "$R/ota_conf.il" || exit 1
eval "$($PYTHON -c 'import sys; sys.path.insert(0, "gen"); from conf import load; c = load("ota"); print("L=%s; C=%s; T=\"%s\"" % (c["cell"]["library"], c["cell"]["name"], " ".join(b["name"] for b in c["benches"])))')"
cd "$R" || exit 1; cdslib "$LIB=$B/$LIB" > cds.lib; [ ! -d "$L" ] || echo "DEFINE $L $R/$L" >> cds.lib
run() {                                         # csh lines in the run folder, with the Cadence tools and the settings
  { printf 'source %s\ncd %s\n' "$CADENCE_ENV" "$R"
    printf 'setenv SG_EX %s; setenv SG_PORT %s; setenv SG_GEN %s; setenv SG_DATE %s; setenv CDS_Netlisting_Mode Analog; setenv SG13G2_DIR %s\n' "$R" "$P" "$G" "$(date +%F)" "$B/$LIB"
    printf 'setenv SPECTRE_DEFAULTS "-ahdlshipdbdir=%s/run/sim/va"\n' "$W"; cat; } > "$1.csh"; eda "$R/$1.csh"; }
skill() { echo "$QUEUE timeout ${TIME_LIMIT:?not set: run this with make} virtuoso -nograph -log ./$1.log -replay $P/example/$1.il < /dev/null >& /dev/null"; }
fail() { echo "FAIL  $1"; exit 1; }
if has sheets; then
  { cat "$G/si.env"; printf 'simLibName = "%s"\nsimCellName = "%s"\nhnlNetlistFileName = "ota.cdl"\nsimReNetlistAll = '"'"'t\n' "$L" "$C"; } > si.env
  { skill ota; echo "grep -q '^DEFINE $L ' cds.lib || echo 'DEFINE $L $R/$L' >> cds.lib"; echo 'si -batch -command netlist >& si.out'; } | run sheets
  [ -s ota.cdl ] || { cat ota.txt; errors ota.log; tail -5 si.out; fail "the netlist of the amplifier"; }
  cat ota.txt; errors ota.log; ! grep -q '^[a-z]* nil$' ota.txt || fail "drawing the sheets"
fi
if has layout; then
  rm -f ota.gds; { skill layout; echo "strmout -library $L -topCell $C -view layout -strmFile ota.gds -layerMap $B/$LIB/$LIB.layermap -logFile strm.log -convertPin geometry -flattenPcells >& strm.out"; } | run layout
  cat layout.txt; errors layout.log; [ -s ota.gds ] && ! grep -q '^layout nil' layout.txt || { tail -5 strm.out; fail "drawing the layout"; }
fi
if has benches; then
  skill benches | run benches; cat benches.log.txt; errors benches.log; [ -s benches.txt ] || fail "the test benches in ADE Assembler"; cat benches.txt
  for b in $T; do rm -rf "$L/$b/maestro"; cp -r "saved_$b" "$L/$b/maestro"; rm -rf "$L/$b/maestro/results"; sed -i "s#$R/[^<\"]*#./simulation#g" "$L/$b"/maestro/*.state; grep -q . "$L/$b/maestro/active.state" || fail "the set-up of $b"; done
  ! grep -rhF -e "$R" -e "$B" "$L"/tb_*/maestro || fail "a path of this machine in a view maestro"
fi
if has check; then cd "$P" && $PYTHON example/ota.py; fi
