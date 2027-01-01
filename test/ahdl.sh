#!/bin/sh
# make ahdl: puts the compiled Verilog-A into the library (models/ahdl), then uses it from a copy in another place with read-only files, as a
# Perforce workspace has them: nothing may be compiled there, and every current must be the same as when compiled afresh. Two licences, or one after the other with SPECTRE_JOBS = 1.
# Spectre rejects a compiled file whose time has changed (copy with cp -p; in Perforce the file type modifier +m) and a folder it may not write
# to (it makes a lock there). It then compiles again, which takes a minute and gives the same result.
. test/common.sh; M=$B/$LIB/models; A=$W/run/ahdl; D=$B/spec/lvsall.scs; need "$D" "make netlist"
[ -d "$A" ] && chmod -R u+w "$A"; rm -rf "$W/run/ahdl" "$M/ahdl"
mkdir -p "$A/one" "$A/two" "$A/nqs" "$A/lib" "$M/ahdl"      # Spectre writes only into a folder that exists
sed "s#\"[^\"]*$MODEL.scs\"#\"$M/$MODEL.scs\"#" "$D" > "$A/one/a.scs"; sed "s#\"[^\"]*$MODEL.scs\"#\"$A/lib/models/$MODEL.scs\"#" "$D" > "$A/two/a.scs"
printf 'simulator lang=spectre\nahdl_include "%s/va/psp103/psp103_nqs.va"\nR0 (a 0) resistor r=1\n' "$M" > "$A/nqs/a.scs"
cat > "$A/go.csh" <<X
source $CADENCE_ENV
setenv CDS_AHDL_REUSE_LIB NO
set ship = "-ahdlshipdbdir=$M/ahdl -ahdlshipdbmode=create_or_update"
# the slowest module by itself; the netlist then takes it from the folder or compiles it too
sh -c "cd $A/nqs; timeout 200 spectre -64 -va,compileall \$ship a.scs =log a.log" $TOGETHER
sh -c "cd $A/one; timeout 200 spectre -64 \$ship a.scs -raw a.raw -format nutascii =log a.log" $TOGETHER
wait
cp -rp $M/. $A/lib/models; find $A/lib -type f | xargs chmod a-w; cd $A/two
setenv SPECTRE_DEFAULTS "-ahdlshipdbdir=$A/lib/models/ahdl"
timeout 200 spectre -64 a.scs -raw a.raw -format nutascii =log a.log
X
eda "$A/go.csh" > "$A/out" 2>&1
n() { grep -c "$1" "$A/$2/a.log"; }
for i in nqs one two; do echo "$i: compiled $(n '^Compiling ahdlcmi' $i), taken from the library $(n '^Finished copying files from' $i); $(grep -E 'completes|terminated' "$A/$i/a.log"); $(grep 'elapsed' "$A/$i/a.log" | tail -1)"; done
$PYTHON - "$A" <<'X' && [ "$(n '^Compiling ahdlcmi' two)" = 0 ] && [ "$(n '^Finished copying files from' two)" -gt 0 ] && echo "PASS  compiled models" || { echo "FAIL  compiled models"; exit 1; }
import sys, glob, os
r = []
for i in ('one', 'two'):
    f = [x for x in glob.glob(f'{sys.argv[1]}/{i}/a.raw*/**', recursive=True) + glob.glob(f'{sys.argv[1]}/{i}/a.raw') if os.path.isfile(x)]
    r.append([l for x in sorted(set(f)) for l in open(x, errors='replace') if not l.startswith(('Date', 'Title', 'Command'))])
print('lines of results', len(r[0]), len(r[1]), 'identical' if r[0] == r[1] and r[0] else 'DIFFERENT'); sys.exit(not (r[0] == r[1] and r[0]))
X
