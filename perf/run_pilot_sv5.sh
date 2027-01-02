#!/usr/bin/env bash
# Pilote perception sv5 (lot 2) — chaine REPRENABLE (relancer la meme commande apres un redemarrage du conteneur : rien n'est refait deux fois).
#  1. collecte (sv5_collect.py : reprend en sautant les parties deja stockees dans manifest.jsonl ; les parties en cours au moment d'un arret sont rejouees) ;
#  2. entrainement des bras sv5 et ctrl, graines 0 et 1, SEQUENTIEL (train_sv5_pilot.py : reprise depuis head_latest.pt, checkpoint + .sha256 a chaque epoque) ;
#  3. comparaison sv5 vs ctrl sur le TEST hors ligne ; 4. fumee technique en partie (graines techniques non numeriques).
# nice 19, 2 travailleurs / 2 fils. Aucune evaluation confirmatoire (bloc 93 M NON consomme). Sorties : chemins ABSOLUS sous /home/user/sv5_pilot.
# Lancer : nohup bash perf/run_pilot_sv5.sh >> /home/user/sv5_pilot/logs/pipeline.log 2>&1 &
set -uo pipefail
WT="$(cd "$(dirname "$0")/.." && pwd)"; P=/home/user/sv5_pilot; L=$P/logs; R=$P/runs; mkdir -p "$L" "$R" "$P/data"
DATA="$P/data/sv5_shard_*.npz"; EPOCHS=${EPOCHS:-80}; GAMES=${GAMES:-800}
export OFSI_SPAWNVIEW=v5
echo $$ > "$L/pipeline.pid"
echo "$(date -u +%FT%TZ) collecte (reprenable) : $GAMES parties"
echo "--- lancement/reprise $(date -u +%FT%TZ)" >> "$L/collect.log"
bash "$WT/perf/env_perception.sh" "$WT/ofsi/rl2/sv5_collect.py" --out "$P/data" --games "$GAMES" --workers 2 --k 4 --horizon 100 --shard 20 >> "$L/collect.log" 2>&1 || { echo "ECHEC collecte"; exit 1; }
echo "$(date -u +%FT%TZ) collecte terminee : $(ls $DATA 2>/dev/null | wc -l) fragments"
for s in 0 1; do
  for arm in sv5 ctrl; do
    out="$R/${arm}_s${s}"
    if [ -f "$out/final.json" ]; then echo "deja fait : $out"; continue; fi
    echo "$(date -u +%FT%TZ) entrainement $arm graine $s -> $out"
    bash "$WT/perf/env_perception.sh" "$WT/ofsi/rl2/train_sv5_pilot.py" --data "$DATA" --arm "$arm" --seed "$s" --epochs "$EPOCHS" --out "$out" >> "$L/train_${arm}_s${s}.log" 2>&1 || echo "ECHEC entrainement $arm $s"
  done
  [ -f "$R/compare_s${s}.json" ] || bash "$WT/perf/env_perception.sh" "$WT/ofsi/rl2/train_sv5_pilot.py" --data "$DATA" --compare "$R/sv5_s${s},$R/ctrl_s${s}" --out "$R/compare_s${s}.json" > "$L/compare_s${s}.log" 2>&1 || echo "ECHEC comparaison $s"
done
if [ ! -f "$P/smoke.json" ]; then
  echo "$(date -u +%FT%TZ) fumee technique"
  bash "$WT/perf/env_perception.sh" "$WT/ofsi/rl2/sv5_smoke.py" --agents "sv5head:argmax:$R/sv5_s0/head_best.pt,sv5head:argmax:$R/ctrl_s0/head_best.pt,spawngreedy:runs/_snap/spawn_it2b_last.pt" --out "$P/smoke.json" > "$L/smoke.log" 2>&1 || echo "ECHEC fumee"
fi
echo "$(date -u +%FT%TZ) pipeline termine"
