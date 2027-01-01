#!/bin/bash
# make menu: the menu in real Virtuoso windows on the display TEST_DISPLAY, or a hidden one. Sessions side by side (PARTS): layout (DRC with errors
# made on purpose, GDS, KLayout) and schematic (LVS of a pair that matches and of one that does not, the small tools, documents, corners), calibre (the Calibre menu on the amplifier of the example).
# Results and screenshots in $WORK/run/menu/<part>.
. test/common.sh; need "$B/sgtest" "make lib"
OTA=$($PYTHON -c 'import sys; sys.path.insert(0, "gen"); from conf import load; print(load("ota")["cell"]["library"])')
[ -d "$W/run/ota/$OTA" ] || OTA="sheets layout" bash example/ota.sh > /dev/null || { echo "FAIL  drawing the amplifier"; exit 1; }
rm -rf "$W/run/menu"; mkdir -p "$W/run/menu"; cd "$W/run/menu" || exit 1
if [ -n "$TEST_DISPLAY" ]; then echo "$TEST_DISPLAY" > disp; [ -z "$TEST_XAUTHORITY" ] || export XAUTHORITY=$TEST_XAUTHORITY; X=
else                                          # only this user gets in: with a key
 key=$(mcookie); xauth -q -f server.auth add :0 . "$key" || { echo "FAIL  no key for the hidden display (xauth, mcookie)"; exit 1; }
 Xvfb -displayfd 3 -screen 0 1600x1000x24 -auth "$PWD/server.auth" 3> disp > xvfb.log 2>&1 & X=$!; for i in 1 2 3 4 5 6 7 8; do [ -s disp ] && break; sleep .5; done
 # the key for the programs here, and for the sessions: good for any host name, because a container has its own
 xauth -q -f here.auth add ":$(tr -d : < disp)" . "$key"; xauth -f here.auth nlist | sed 's/^..../ffff/' | xauth -q -f any.auth nmerge -
 export XAUTHORITY=$PWD/here.auth; TEST_XAUTHORITY=$PWD/any.auth; fi
D=":$(tr -d : < disp)"; bad=0
# every item of the menu must be used by the steps
for f in $(sed -n '/^procedure(sgmMenu(/,/hiCreatePulldownMenu(name sgConf/p' "$P/runtime/menu.ils" | grep -o '"sgm[A-Z][A-Za-z]*(' | tr -d '"(' | sort -u); do
 grep -q "$f(" "$P/test/menu.il" || { echo "not tested: $f"; bad=1; }; done
i=0; J=${SPECTRE_JOBS:-1}; set -- ${PARTS:=layout schematic calibre}; [ $# -gt "$J" ] && export MENU_LIMIT=$((340 * $#)) || export MENU_LIMIT=340
for part in $PARTS; do                         # SPECTRE_JOBS sessions at a time: each waits until enough of those before it have ended
 i=$((i + 1)); T=$W/run/menu/$part; mkdir -p "$T"
 ( trap 'touch "$T/ended"' EXIT; until [ $((i - $(ls "$W"/run/menu/*/ended 2> /dev/null | wc -l))) -le "$J" ]; do sleep 1; done
   cd "$T" || exit 1; cdslib "$LIB=$B/$LIB" "sgtest=$B/sgtest" "$OTA=$W/run/ota/$OTA" > cds.lib; cp "$B/$LIB/display.drf" .
   printf 'foreach(v (list "VSEL_UseNextLicense" "VLSL_UseNextLicense" "VLSXL_UseNextLicense" "ADEL_UseNextLicense" "ADEXL_UseNextLicense" "ADE_UseNextLicense" "Explorer_UseNextLicense") errset(envSetVal("license" v (quote string) "always")))\nload("%s")\n' "${MENU_IL:-$P/test/menu.il}" > .cdsinit
   cat > go.csh <<X
source $CADENCE_ENV
if (-f $CALIBRE_ENV) source $CALIBRE_ENV
cd $T
setenv SG13G2_KLAYOUT $KLAYOUT_EDA; setenv SG13G2_CALIBRE $CALIBRE_EDA; setenv SG_EX $T; setenv SG_PORT $P; setenv SG_GEN $G; setenv SG_PART $part; setenv SG_OTA $W/run/ota; setenv DISPLAY $D${TEST_XAUTHORITY:+; setenv XAUTHORITY $TEST_XAUTHORITY}
timeout ${TL:-300} virtuoso -log ./v.log < /dev/null >& /dev/null
X
   eda "$T/go.csh" ) > "$T/out" 2>&1 &
 V="$V $!"
done
$PYTHON - "$D" $V <<'P'
# a picture of the screen for each file shot_x that the steps leave, as long as a session runs
import glob, os, sys, time
from PIL import ImageGrab
t = time.time()
def alive(p):
    try: return open(f'/proc/{p}/stat').read().rsplit(')', 1)[1].split()[0] != 'Z'
    except OSError: return False
def click(display, title):
    """presses the Run button of the window of Calibre Interactive with this title"""
    from Xlib import X, display as xd
    from Xlib.ext import xtest
    d = xd.Display(display); found = []
    def walk(w):
        try:
            if title in (w.get_wm_name() or '') and w.get_attributes().map_state == X.IsViewable: found.append(w)
            for c in w.query_tree().children: walk(c)
        except Exception: pass                 # a window that closed meanwhile
    walk(d.screen().root)
    if not found: return print('no window', title)
    w = found[-1]; d.screen().root.warp_pointer(0, 0); w.configure(stack_mode=X.Above); d.sync(); time.sleep(.5)
    p = w.translate_coords(d.screen().root, 0, 0); xtest.fake_input(d, X.MotionNotify, x=-p.x + RUN[0], y=-p.y + RUN[1])
    for e in (X.ButtonPress, X.ButtonRelease): d.sync(); time.sleep(.2); xtest.fake_input(d, e, 1)
    d.sync()
sys.path.insert(0, os.environ['PORT'] + '/gen')
from conf import KIT
RUN = KIT['menu_test']['run_button']           # its place in that window
pressed, seen = {}, set()
def titles(w, d):
    """the titles of the windows that are on the screen"""
    from Xlib import X
    try:
        name = w.get_full_property(d.intern_atom('_NET_WM_NAME'), 0); name = name.value.decode() if name else w.get_wm_name()
        if name and w.get_attributes().map_state == X.IsViewable: seen.add(str(name))
        for c in w.query_tree().children: titles(c, d)
    except Exception: pass                     # a window that closed meanwhile
from Xlib import display as xd
screen = xd.Display(sys.argv[1])
while time.time() - t < int(os.environ["MENU_LIMIT"]) and any(alive(p) for p in sys.argv[2:]):
    for f in glob.glob('*/shot_?'):
        if not os.path.exists(f + '.png'): ImageGrab.grab(xdisplay=sys.argv[1]).save(f + '.png')
    for f in glob.glob('*/click_???'):
        # another window can take the click: again, until the run folder has files
        if not os.listdir(os.path.dirname(f) + '/calibre_' + f[-3:].lower()) and time.time() - pressed.get(f, 0) > 8: click(sys.argv[1], open(f).read()); pressed[f] = time.time()
    titles(screen.screen().root, screen); time.sleep(.5)
open('titles', 'w').write('\n'.join(sorted(seen)) + '\n')
P
wait $V
# what the sessions started and left behind: programs that run in the folder of this test
for p in $(ps -u "$(id -u)" -o pid=); do case $(readlink "/proc/$p/cwd") in "$W/run/menu/"*) kill -9 "$p" 2> /dev/null;; esac; done
[ -z "$X" ] || kill $X
for part in $PARTS; do
 echo "== $part"; cat $part/menu.txt; errors $part/v.log
 grep -q '^end' $part/menu.txt && ! grep -q ' nil$' $part/menu.txt && ! grep -q 'Error\*' $part/v.log || { echo "failed: $part"; bad=1; }
done
[ -z "$(find "$W/run/menu" -name "*.oa-")" ] || { echo "a session ended with cells open for editing"; bad=1; }
# every message has its window on the screen, and the messages of config/kit.toml were given
$PYTHON - $PARTS <<'P' || bad=1
import os, re, sys
sys.path.insert(0, os.environ['PORT'] + '/gen')
from conf import KIT
T = KIT['menu_test']; seen = open('titles').read().split('\n'); said = {p: re.findall(r'(?m)^message, (.*)$', open(p + '/menu.txt').read()) for p in sys.argv[1:] if os.path.exists(p + '/menu.txt')}; bad = 0
for p, l in said.items():
    for t in sorted({m.split(': ')[0] for m in l}):
        if not any(t in s and s.startswith(T['title']) for s in seen): print(f'{p}: no window with the title {T["title"]}: {t}'); bad = 1
    for m in T['messages'].get(p, []):
        if not any(re.match(m, x) for x in l): print(f'{p}: the message is missing: {m}'); bad = 1
print(f'{sum(map(len, said.values()))} messages, windows seen: {", ".join(s for s in seen if s.startswith(T["title"] + ":"))}'); sys.exit(bad)
P
[ $bad = 0 ] && echo "PASS  menu" || { echo "FAIL  menu"; exit 1; }
