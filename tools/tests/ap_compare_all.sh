#!/bin/bash
# v0.4.3: runs ap_compare.py for 14 characters x {v0.4.2 baseline bea55fc, this build}, PAR at a time
cd "$(dirname "$0")"
OUT=${1:-$(cd ../.. && pwd)/work/v043-autopilot}; NS=${NS:-20}; mkdir -p "$OUT"
BASE=/tmp/v042base-game; rm -rf "$BASE"; mkdir -p "$BASE"
git -C ../.. show bea55fc:game/index.html > "$BASE/index.html"; ln -s "$(cd ../../game && pwd)/assets" "$BASE/assets"
NEW="$(cd ../../game && pwd)"
jobs=(); p=9100
for m in mara kira lyra sera iris hera aria vess suki lexi taka kurumi red gray; do
  for b in base new; do p=$((p+1)); if [ $b = base ]; then d=$BASE; else d=$NEW; fi; jobs+=("$d $p $m $NS $OUT/$b-$m.json"); done
done
printf '%s\n' "${jobs[@]}" | xargs -P ${PAR:-6} -L 1 bash -c '/workspace/sonic/.venv-art/bin/python ap_compare.py "$0" "$1" "$2" "$3" "$4" > "$4.log" 2>&1'
echo DONE > "$OUT/DONE"
