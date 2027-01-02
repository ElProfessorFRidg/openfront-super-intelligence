#!/usr/bin/env bash
# DEBIT de bout en bout des surcharges OFSI_TICKS (adapter/ticks.mts) : voie de base (OFSI_FAST=1, sans surcharge de ticks) contre chaque variante,
# MEMES parties (meme graine par repetition, professeur v5 deterministe), voies ENTRELACEES et ordre ALTERNE a chaque repetition (biais thermique equilibre).
# Mesures par partie : dec_per_s (bout en bout, Python + demon) et engine_ticks_per_s (ticks moteur seuls, OFSI_PHASE_TIMING).
# A lancer SEUL et sous verrou :  flock -x /tmp/ofsi_timing.lock bash perf/bench_ticks.sh OUT
# Variables : H=300 REPS=3 CASES="World:100,Britannia:100,Europe:20" LANES="base= clusters=clusters all=1" (nom=valeur d'OFSI_TICKS ; vide = base)
set -uo pipefail
cd "$(dirname "$0")/.."
OUT=${1:?OUT}; mkdir -p "$OUT"
PY=${PY:-/home/user/openfront-super-intelligence/.venv/bin/python}
export OFSI_OBS=${OFSI_OBS:-v3} OFSI_FRACS=${OFSI_FRACS:-fine} PATH=$PWD/tools/node24/node_modules/.bin:$PATH
H=${H:-300}; REPS=${REPS:-3}; CASES=${CASES:-"World:100,Britannia:100,Europe:20"}; LANES=${LANES:-"base= clusters=clusters all=1"}
{ uptime; cat /proc/loadavg; pgrep -af 'daemon.mts|bench_engine|scaling_probe|diff_engine|ppo|train' | grep -v pgrep; } > "$OUT/env_avant.txt"
read -r -a LA <<< "$LANES"
for C in ${CASES//,/ }; do for R in $(seq 1 "$REPS"); do
  ORDER=("${LA[@]}"); if [ $((R % 2)) -eq 0 ]; then ORDER=(); for ((i=${#LA[@]}-1; i>=0; i--)); do ORDER+=("${LA[$i]}"); done; fi
  for LV in "${ORDER[@]}"; do L=${LV%%=*}; V=${LV#*=}
    EXTRA=(); [ -n "$V" ] && EXTRA=(--fast-env "OFSI_TICKS=$V")
    "$PY" perf/bench_engine.py --lane fast --fast 1 "${EXTRA[@]}" --cases "$C" --horizon "$H" --games 1 --seed "bt${R}x" \
      | "$PY" -c "import sys,json
for l in sys.stdin:
    d=json.loads(l)
    if 'dec_per_s' in d: d.update(lane='$L', ticks='$V', rep=$R); print(json.dumps(d))" >> "$OUT/bench.jsonl" 2>>"$OUT/bench.err"
  done
done; done
{ uptime; cat /proc/loadavg; } > "$OUT/env_apres.txt"
"$PY" perf/bench_ticks_summary.py "$OUT/bench.jsonl" > "$OUT/summary.txt"; cat "$OUT/summary.txt"
