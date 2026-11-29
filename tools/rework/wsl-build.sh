#!/bin/bash
# Run build.sh with the toolchain from tools/rework/build-toolchain.sh.
#
# usage: tools/rework/wsl-build.sh STOCK.HEX OUTDIR [build.sh flags...]
#   e.g. tools/rework/wsl-build.sh MECHEN_M30.HEX build-rework --test --theme themes/m30-rework
# From Windows: wsl -d Ubuntu -- bash tools/rework/wsl-build.sh ...  (run it from the repo root;
# a script file keeps wsl.exe from expanding the shell variables of an inline command)
# Writes OUTDIR.log next to OUTDIR and prints the result, the test summary and the SHA-256.
set -uo pipefail
[ $# -ge 2 ] || { sed -n '2,8p' "$0"; exit 2; }
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
STOCK=$(realpath "$1"); OUT=$(realpath -m "$2"); shift 2
M30=${M30_TOOLS:-/opt/m30}
export PATH=$M30/cross/bin:/usr/local/bin:/usr/bin:/bin
export ATJBOOTTOOL=${ATJBOOTTOOL:-$M30/rockbox/utils/atj2137/atjboottool/atjboottool}
export QEMU=${QEMU:-qemu-mipsel} PYTHON=${PYTHON:-python3} BUILD_CHANNEL=${BUILD_CHANNEL:-dev}
cd "$ROOT"
s=$(date +%s)
./build.sh "$@" "$STOCK" "$OUT" > "$OUT.log" 2>&1
r=$?
echo "exit=$r seconds=$(( $(date +%s) - s ))  log: $OUT.log"
grep -E '^== |FAIL|unexpected|differs|found .*expected|Error|error:' "$OUT.log" | grep -v PASS | tail -40
sed -n '/== QEMU tests/,$p' "$OUT.log" | tail -22
[ -f "$OUT/MECHEN_M30.HEX" ] && sha256sum "$OUT/MECHEN_M30.HEX"
exit $r
