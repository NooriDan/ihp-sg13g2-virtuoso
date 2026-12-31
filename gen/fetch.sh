#!/bin/sh
# make fetch: IHP's Open PDK at the tested commit (config/kit.toml), only that commit
set -e
: "${IHP:?run this through make}"
eval "$("$PYTHON" -c 'import sys; sys.path.insert(0, "gen"); from conf import KIT; s = KIT["source"]; print("R=%s C=%s" % (s["repository"], s["commit"]))')"
[ -d "$IHP/.git" ] || git init -q "$IHP"
cd "$IHP"; [ "$(git rev-parse -q --verify HEAD || true)" = "$C" ] || { git fetch -q --depth 1 "$R" "$C"; git checkout -q "$C"; }
git submodule update -q --init --depth 1 -- ihp-sg13g2 2>/dev/null || true
echo "$IHP is at $(git rev-parse HEAD)"
