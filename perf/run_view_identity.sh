#!/usr/bin/env bash
# Preuves d'IDENTITE des voies rapides view/boat/ghost (et de OFSI_FAST=1 qui les inclut) sur parties LONGUES. Non chronometre : priorite minimale (nice 19).
# Usage : bash perf/run_view_identity.sh OUT_DIR STREAM     (STREAM = a | b : deux flux independants lancables en parallele ; tout le reste en variables)
#   H=600 HN=1000 REF_REV=a6f2616 (revision de l'adaptateur de reference GELE ; doit exister dans le depot ou deja exportee dans vendor/openfront-engine/osi_ref_<rev>)
set -uo pipefail
cd "$(dirname "$0")/.."
OUT=${1:?OUT}; STREAM=${2:-a}; mkdir -p "$OUT"
PY=${PY:-/home/user/openfront-super-intelligence/.venv/bin/python}
export OFSI_OBS=${OFSI_OBS:-v3} OFSI_FRACS=${OFSI_FRACS:-fine} PATH=$PWD/tools/node24/node_modules/.bin:$PATH
H=${H:-600}; HN=${HN:-1000}; REF_REV=${REF_REV:-a6f2616}
D="nice -n 19 $PY perf/diff_engine.py"
if [ "$STREAM" = a ]; then
  $D --ref-mode flag --snaphash --fast 1 --cases Europe:20 --horizon 12 --selftest > "$OUT/a0_selftest_all_snap.jsonl" 2>"$OUT/a0.err"
  OFSI_VIEWLESS_BREAK=plandriven $D --ref-mode flag --snaphash --fast view --cases Iceland:100:compact --horizon 60 > "$OUT/a1_negative_plandriven.jsonl" 2>/dev/null
  # toutes les voies rapides vs branches de reference de l'adaptateur courant, snapshot complet compare a chaque decision
  $D --ref-mode flag --snaphash --fast 1 --cases "World:100,Britannia:100,Iceland:100:compact" --horizon "$H" --seed dif > "$OUT/a2_all_flag_dif.jsonl" 2>"$OUT/a2.err"
  # fin de partie / nucleaire : difficulte Impossible, horizon long
  $D --ref-mode flag --snaphash --fast 1 --difficulty Impossible --cases "Europe:20,Africa:20:compact" --horizon "$HN" --seed nuk > "$OUT/a3_all_flag_impossible.jsonl" 2>"$OUT/a3.err"
else
  $D --ref-mode flag --snaphash --fast 1 --cases "Europe:20,Africa:20:compact,Europe:100" --horizon "$H" --seed dif > "$OUT/b1_all_flag_dif.jsonl" 2>"$OUT/b1.err"
  # vs adaptateur de reference GELE (revision REF_REV, sans le drapeau), autre graine
  $D --ref-rev "$REF_REV" --fast 1 --cases "World:100,Britannia:100,Africa:20:compact" --horizon "$H" --seed frz > "$OUT/b2_all_frozen_frz.jsonl" 2>"$OUT/b2.err"
  # chaque voie nouvelle seule (sans les voies STR-060), autre graine
  $D --ref-mode flag --snaphash --fast view,boat,ghost --cases "Britannia:100,Iceland:100:compact" --horizon "$H" --seed lng > "$OUT/b3_new_flag_lng.jsonl" 2>"$OUT/b3.err"
  $D --ref-mode flag --snaphash --fast 1 --cases "GiantWorldMap:100" --horizon 300 --seed gia > "$OUT/b4_all_flag_giant.jsonl" 2>"$OUT/b4.err"
fi
grep -h '"summary"\|"selftest"' "$OUT"/*.jsonl
echo "termine : $OUT ($STREAM)"
