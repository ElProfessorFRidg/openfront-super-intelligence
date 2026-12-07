#!/usr/bin/env bash
# Pilote perception sv5 (lot 2) : attend la fin de la collecte (PID dans logs/collect.pid), puis entraine les bras sv5 et ctrl (2 graines chacun, SEQUENTIEL,
# 2 fils torch, nice 19), compare sv5 vs ctrl sur le TEST hors ligne, puis controle technique (fumee) en partie sur graines techniques non numeriques.
# Aucune evaluation confirmatoire (bloc 93 M NON consomme). Sorties : chemins ABSOLUS sous /home/user/sv5_pilot.
# Lancer : nohup bash perf/run_pilot_sv5.sh > /home/user/sv5_pilot/logs/pipeline.log 2>&1 &
set -uo pipefail
WT="$(cd "$(dirname "$0")/.." && pwd)"; P=/home/user/sv5_pilot; L=$P/logs; R=$P/runs; mkdir -p "$L" "$R"
DATA="$P/data/sv5_shard_*.npz"; EPOCHS=${EPOCHS:-80}
export OFSI_SPAWNVIEW=v5
if [ -f "$L/collect.pid" ]; then
  CP=$(cat "$L/collect.pid"); echo "$(date -u +%FT%TZ) attente de la collecte (PID $CP)"
  while kill -0 "$CP" 2>/dev/null; do sleep 120; done
fi
echo "$(date -u +%FT%TZ) collecte terminee : $(ls $DATA 2>/dev/null | wc -l) fragments"; tail -2 "$L/collect.log"
for s in 0 1; do
  for arm in sv5 ctrl; do
    out="$R/${arm}_s${s}"
    if [ -f "$out/final.json" ]; then echo "deja fait : $out"; continue; fi
    echo "$(date -u +%FT%TZ) entrainement $arm graine $s -> $out"
    bash "$WT/perf/env_perception.sh" "$WT/ofsi/rl2/train_sv5_pilot.py" --data "$DATA" --arm "$arm" --seed "$s" --epochs "$EPOCHS" --out "$out" > "$L/train_${arm}_s${s}.log" 2>&1 || echo "ECHEC entrainement $arm $s"
  done
  bash "$WT/perf/env_perception.sh" "$WT/ofsi/rl2/train_sv5_pilot.py" --data "$DATA" --compare "$R/sv5_s${s},$R/ctrl_s${s}" --out "$R/compare_s${s}.json" > "$L/compare_s${s}.log" 2>&1 || echo "ECHEC comparaison $s"
done
echo "$(date -u +%FT%TZ) fumee technique"
bash "$WT/perf/env_perception.sh" "$WT/ofsi/rl2/sv5_smoke.py" --agents "sv5head:argmax:$R/sv5_s0/head_best.pt,sv5head:argmax:$R/ctrl_s0/head_best.pt,spawngreedy:runs/_snap/spawn_it2b_last.pt" --out "$P/smoke.json" > "$L/smoke.log" 2>&1 || echo "ECHEC fumee"
echo "$(date -u +%FT%TZ) pipeline termine"
