#!/usr/bin/env bash
# Campagne de mesure Python/inference (a lancer SOUS VERROU : flock -x /tmp/ofsi_timing.lock bash perf/run_pyperf.sh OUT CKPT OBS_PKLS [CARTE:BOTS] [SECS])
# OBS_PKLS : observations reelles enregistrees par perf/py_phase_probe.py --record (liste separee par des virgules).
set -u
OUT=$1; CK=$2; OBS=$3; MAP=${4:-World:100}; SECS=${5:-60}; PY=${PY:-python}
mkdir -p "$OUT"; uptime > "$OUT/uptime_avant.txt"
export OFSI_OBS=${OFSI_OBS:-v3} OFSI_FRACS=${OFSI_FRACS:-fine} OFSI_SPAWNFEAT=${OFSI_SPAWNFEAT:-share}
for v in "0 0" "1 0" "0 1" "1 1"; do set -- $v
  OFSI_FASTINF=$1 OFSI_PACKENC=$2 $PY perf/infer_bench.py "$CK" "$OBS" --threads 1 --batch 1 --split --reps 2 2>/dev/null >> "$OUT/infer_b1.jsonl"
done
for v in "0 0" "1 1"; do set -- $v
  OFSI_FASTINF=$1 OFSI_PACKENC=$2 $PY perf/infer_bench.py "$CK" "$OBS" --threads 1,2,4 --batch 4,8 2>/dev/null >> "$OUT/infer_sweep.jsonl"
done
for v in "0 0" "1 1" "0 0" "1 1"; do set -- $v      # alterne avant/apres (2 tours) : limite la derive de la machine partagee
  OFSI_FASTINF=$1 OFSI_PACKENC=$2 $PY perf/py_scaling_probe.py "$CK" "$MAP" 1,2,4 "$SECS" 2>/dev/null >> "$OUT/scaling_neural.jsonl"
done
$PY perf/py_scaling_probe.py teacher5 "$MAP" 1,2,4 "$SECS" 2>/dev/null >> "$OUT/scaling_teacher5.jsonl"
uptime > "$OUT/uptime_apres.txt"
