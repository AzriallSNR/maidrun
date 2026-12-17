#!/bin/bash
# v0.4.4 checkpoints: autopilot clears for this build only (14 characters x NS seeds), compared with the v0.4.3 average 18.93/20 (work/v043-autopilot)
cd "$(dirname "$0")"
OUT=${1:-$(cd ../.. && pwd)/work/v044-ckpt-autopilot}; NS=${NS:-20}; mkdir -p "$OUT"
NEW="$(cd ../../game && pwd)"
jobs=(); p=9200
for m in mara kira lyra sera iris hera aria vess suki lexi taka kurumi red gray; do p=$((p+1)); jobs+=("$NEW $p $m $NS $OUT/new-$m.json"); done
printf '%s\n' "${jobs[@]}" | xargs -P ${PAR:-6} -L 1 bash -c '/workspace/sonic/.venv-art/bin/python ap_compare.py "$0" "$1" "$2" "$3" "$4" > "$4.log" 2>&1'
echo DONE > "$OUT/DONE"
