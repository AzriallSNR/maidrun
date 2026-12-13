#!/bin/sh
# Copy the scores file to a dated backup. Usage: ./backup.sh [data-dir] [backup-dir]
# Safe while the server runs: the server only ever replaces scores.json atomically, so a copy is always a complete file.
set -eu
DATA="${1:-${DATA_DIR:-./data}}"; OUT="${2:-./backups}"
[ -f "$DATA/scores.json" ] || { echo "no $DATA/scores.json yet" >&2; exit 1; }
mkdir -p "$OUT"
DEST="$OUT/scores-$(date +%Y%m%d-%H%M%S).json"
cp "$DATA/scores.json" "$DEST"
echo "$DEST"
# keep the newest 30
ls -1t "$OUT"/scores-*.json | tail -n +31 | while read -r f; do rm -f "$f"; done
