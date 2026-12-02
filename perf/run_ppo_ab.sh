#!/usr/bin/env bash
# A/B de debit ET d'identite de ppo2 (petit budget) : variantes de drapeaux alternees, MEME graine ; chaque run ecrit dans OUT/<variante>_<tour>/runs/t (jamais dans runs/ du depot).
# Usage (sous verrou) : flock -x /tmp/ofsi_timing.lock bash perf/run_ppo_ab.sh OUT CKPT [TOURS] [ENVS]
set -u
OUT=$1; CK=$2; ROUNDS=${3:-2}; ENVS=${4:-4}; PY=${PY:-python}; W=$(cd "$(dirname "$0")/.." && pwd)
export OFSI_OBS=${OFSI_OBS:-v3} OFSI_FRACS=${OFSI_FRACS:-fine} OFSI_SPAWNFEAT=${OFSI_SPAWNFEAT:-share}
ARGS="--name t --envs $ENVS --T 32 --updates 3 --mb 64 --epochs 2 --device cpu --seed 0 --real --kl-ref 1.0 --init $CK"
uptime > "$OUT.uptime_avant.txt" 2>/dev/null || { mkdir -p "$OUT"; uptime > "$OUT.uptime_avant.txt"; }
for r in $(seq 1 "$ROUNDS"); do
  for v in "A 0 0 0" "B 1 1 1" "C 1 1 0"; do set -- $v
    d="$OUT/$1_$r"; mkdir -p "$d"
    (cd "$d" && OFSI_FASTINF=$2 OFSI_PACKENC=$3 OFSI_INFER_THREADS=$4 $PY "$W/ofsi/rl2/ppo2.py" $ARGS > log 2>&1)
  done
done
uptime > "$OUT.uptime_apres.txt"
