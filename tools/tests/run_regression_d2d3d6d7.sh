#!/bin/bash
# Full regression for the D2/D3/D6/D7 build (sequential: several tests share ports). Run from anywhere.
#   phase 2 (2026-12-15): test_art_hookups covers the art hookups D1 / D4 / D5 / D7 sprites / D8
#   playtest pass (2026-12-15): test_playtest_c1_c6 covers C1 chooser buttons, C2 (files on the floor), C3 drops, C4 repair, C5 severity, C6 bolt accuracy
#   v0.4.2 (2026-12-16): test_v042 covers A1 TROJAN no bow, A2 folder nodes, A3 Mara wipe, A4 Hera stocking ninja run, Escape menu, B1 bolt 10,
#     B2 no broken heart, B3 platforms + no deletion behind the camera, butler Red
#   v0.4.3 (2026-12-16): test_v043 covers item 1: the 14 character perks (N8), Mara-Jade wipe kept, select-screen perk line, title version
#   v0.4.4 (2026-12-16): test_menu_tidy covers the title menu tidy: centred 2x2 grid of equal buttons, reading-order keyboard focus, Enter, mouse/touch, hint
#   v0.4.4 (2026-12-17): test_checkpoints covers gameplay item 1: HDD save points (placement in folders + Endless, look, activation, RETRY FROM SAVE, resets, v0.4.3 death screen without a save)
#   v0.4.4 (2026-12-17): test_platforms covers gameplay item 2: platforms (F6): PLAT_CHANCE 0.55, stairs 30% / 3rd step 33%, max 240, reachability without PING, keep-clear zones incl. 200 from save points
#   usage: tools/tests/run_regression_d2d3d6d7.sh [logdir]      TESTS="test_d2d3d6d7 test_round19" runs a subset
HERE="$(cd "$(dirname "$0")" && pwd)"; cd "$HERE"
PY=${PY:-/workspace/sonic/.venv-art/bin/python}
LOG=${1:-$HERE/shots/regress-logs}; mkdir -p "$LOG"
export MAIDRUN_SHOTS=${MAIDRUN_SHOTS:-$HERE/shots}
export MAIDRUN_V039_BUILD=${MAIDRUN_V039_BUILD:-/workspace/maidrun-repo/game}   # released v0.3.9, used by test_d2d3d6d7 for old/new comparisons
export CHROME=${CHROME:-/usr/bin/google-chrome}   # tests that do not hard-code a browser path use this one
run() { local name=$1; shift; local t0=$(date +%s); timeout 2400 $PY "$@" > "$LOG/$name.log" 2>&1; local rc=$?;
  local p=$(grep -c '^PASS\|PASS ' "$LOG/$name.log"); local f=$(grep -c '^FAIL\|FAIL ' "$LOG/$name.log");
  echo "$name rc=$rc pass=$p fail=$f secs=$(( $(date +%s) - t0 ))" >> "$LOG/summary.txt"; }
: > "$LOG/summary.txt"
for t in ${TESTS:-test_v048_startup test_v048_punch test_v048_cache test_v048_ramboost test_v048_viruses test_v048_fans test_v047 test_v046_pass2 test_v045_pass1 test_checkpoints test_platforms test_menu_tidy test_v043 test_v042 test_playtest_c1_c6 test_d2d3d6d7 test_art_hookups test_round23 test_round22 test_round21 test_round20 test_round19 test_round18 test_drop_overclock test_traps_pickups test_firewall test_powerups test_bits test_shoot test_homing test_gameover test_keys test_keys2 test_build test_resolution test_bigmaid_sky test_run_anim test_realuser test_fix_flow test_stretch test_stretch_stop}; do
  case $t in
    test_fix_flow) run $t test_fix_flow.py http://127.0.0.1:8772/ d2flow ;;
    test_stretch) run $t test_stretch.py d2 ;;
    test_stretch_stop) run $t test_stretch_stop.py d2 ;;
    test_realuser) run $t test_realuser.py 8771 d2real ;;
    test_round19) R19_SKIP_AUTOPILOT=1 run $t test_round19.py ;;
    *) run $t $t.py ;;
  esac
done
echo DONE >> "$LOG/summary.txt"
