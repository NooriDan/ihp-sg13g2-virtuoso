# shared by the shell scripts, which make starts in the top folder: the settings, the library name, cds.lib and running csh files
: "${WORK:?run this through make, which reads config/site.mk}"
W=$(cd "$WORK" && pwd); P=$(pwd); G=$W/gen; B=$W/run/build
LIB=$($PYTHON -c 'import sys; sys.path.insert(0, "gen"); from conf import LIB; print(LIB)') || exit 1
MODEL=$($PYTHON -c 'import sys; sys.path.insert(0, "gen"); from conf import load; print(load("models")["ade"]["library"])') || exit 1
eda() { $EDA_SH "$@" < /dev/null; }            # runs a csh file where the Cadence tools work
cdslib() {                                      # Cadence's own libraries, then NAME=PATH pairs
  echo 'DEFINE cdsDefTechLib $CDSHOME/tools/dfII/etc/cdsDefTechLib'; echo 'DEFINE basic $CDSHOME/tools/dfII/etc/cdslib/basic'
  echo 'DEFINE analogLib $CDSHOME/tools/dfII/etc/cdslib/artist/analogLib'; for l in "$@"; do echo "DEFINE ${l%%=*} ${l#*=}"; done; }
[ "${SPECTRE_JOBS:-1}" -gt 1 ] && TOGETHER="&" || TOGETHER=                     # after a command in a csh file: two runs at a time where the setting allows it
errors() { grep -h 'Error\*' "$@" 2>/dev/null | sort | uniq -c | sort -rn | cut -c1-300 | head -8; }
need() { [ -e "$1" ] || { echo "missing: $1 ($2)"; exit 1; }; }
CELL_LIBS=$($PYTHON -c 'import sys; sys.path.insert(0, "gen"); from conf import load; print(*load("cells")["library"])') || exit 1
cellslib() { set -- "$LIB=$B/$LIB"; for l in $CELL_LIBS; do [ ! -d "$W/run/cells/$l" ] || set -- "$@" "$l=$W/run/cells/$l"; done; cdslib "$@"; }      # cds.lib with the kit and the libraries of cells that are built
