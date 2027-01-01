#!/bin/sh
# make project: $WORK/project, a folder to start Virtuoso in, with an empty design library ($DESIGN, else ihp_work)
. test/common.sh; Q=$W/project; D=${DESIGN:-ihp_work}
[ -e "$Q" ] && { echo "$Q exists; left alone"; exit 1; }
need "$W/release/$LIB/tech.db" "make install"
mkdir "$Q" && cd "$Q" || exit 1
{ cat "$CADENCE_ENV"; [ ! -f "$CALIBRE_ENV" ] || cat "$CALIBRE_ENV"; echo "setenv CDS_Netlisting_Mode Analog"; echo "setenv SG13G2_KLAYOUT $KLAYOUT_EDA"; echo "setenv SG13G2_CALIBRE $CALIBRE_EDA"; echo "# the folder of the library, for the model files of test benches"; echo "setenv SG13G2_DIR $W/release/$LIB"; echo "# the compiled Verilog-A of the library, so that Spectre does not compile it again"; echo "setenv SPECTRE_DEFAULTS \"-ahdlshipdbdir=$W/release/$LIB/models/ahdl\""; } > kit.sg13g2.csh
set -- "$LIB=$W/release/$LIB"; for l in $CELL_LIBS; do [ ! -d "$W/release/$l" ] || set -- "$@" "$l=$W/release/$l"; done; cdslib "$@" > cds.lib; cp "$W/release/$LIB/display.drf" display.drf
cat > .cdsinit <<'X'
; the usual Cadence bind keys
foreach(f '("leBindKeys.il" "schBindKeys.il")
  let((p) p = prependInstallPath(strcat("samples/local/" f)) when(isFile(p) loadi(p))))
; no question when a licence is taken: use the next one that is free
foreach(v '("VSEL_UseNextLicense" "VLSL_UseNextLicense" "VLSXL_UseNextLicense" "ADEL_UseNextLicense" "ADEXL_UseNextLicense" "ADE_UseNextLicense" "Explorer_UseNextLicense") errset(envSetVal("license" v 'string "always")))
X
printf '; open the kit library now, so that its menu is in the main window from the start\nwhen(ddGetObj("%s") techGetTechFile(ddGetObj("%s")))\n' "$LIB" "$LIB" >> .cdsinit
cat > mk.il <<X
lib = ddCreateLib("$D" "$Q/$D")
techBindTechFile(lib "$LIB")
o = outfile("$Q/mk.txt") fprintf(o "$D technology: %L\n" techGetTechFile(lib)~>libName) close(o)
exit()
X
printf 'source %s/kit.sg13g2.csh\ncd %s\ntimeout 60 virtuoso -nograph -log ./mk.log -replay ./mk.il < /dev/null >& /dev/null\n' "$Q" "$Q" > mk.csh
eda "$Q/mk.csh"; cat mk.txt; rm -f mk.il mk.csh mk.txt mk.log mk.log.cdslck
