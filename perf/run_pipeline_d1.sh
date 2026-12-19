#!/usr/bin/env bash
# Pipeline D1 — distillation neuronale du professeur `sam_pression` complet (docs/PREREGISTRATION_D1.md, plan ofsi/rl2/d1_verdict.py). REPRENABLE (marqueurs .done ; eval_resume).
# 0. tests + selftest + plan + git propre ; 1. collecte DAgger (eleve it3, beta 0.5, etiquettes TeacherV5E2 sam_pression complet, NorthAmerica 20/100, 60 000 decisions, seed 715) ;
# 2. BC recette it3 (12 epoques, loser-weight 1.0, EMA 0.999, patience 4) sur agregat it3 + nouvelle collecte ; dernier epoque -> runs/_snap/spawn_it4_last.pt ;
# 3. identite technique (chaque bras x2 sur bg99900001-10, issues NON affichees) ; 4. it4 puis it3 sur bg99000001-1080 ; 5. verdict unique.
# Aucune analyse intermediaire : le journal n'affiche que les compteurs d'eval_big (aucune issue n'est lue avant le verdict).
# Lancer : nohup bash perf/run_pipeline_d1.sh >> /tmp/d1_pipeline.log 2>&1 &
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"; . .venv/bin/activate
export PATH="$ROOT/tools/node24/node_modules/.bin:$PATH" PYTHONPATH=. PYTHONUNBUFFERED=1 OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share
OUT=reports/d1; M=$OUT/marqueurs; mkdir -p "$OUT" "$M"; LOG="$OUT/pipeline.log"
say() { echo "[$(date -Is)] $*" | tee -a "$LOG"; }
say "D1 : HEAD $(git rev-parse HEAD)"
# ---- 0. controles
python ofsi/rl2/d1_verdict.py --selftest | tail -1 | tee -a "$LOG"; python ofsi/rl2/d1_verdict.py --plan | grep plan_sha256 | tee -a "$LOG"
python ofsi/rl2/test_teacher_e2.py | tail -1 | tee -a "$LOG"
if [ -n "$(git status --porcelain -- ofsi adapter perf/run_pipeline_d1.sh)" ]; then say "ECHEC : ofsi/, adapter/ ou pipeline modifies (git_dirty) : ARRET"; exit 3; fi
rm -rf vendor/openfront-engine/osi && cp -r adapter vendor/openfront-engine/osi
STUDENT=runs/_snap/spawn_it3_last.pt
[ "$(sha256sum $STUDENT | cut -d' ' -f1)" = "$(cat $STUDENT.sha256)" ] || { say "ECHEC : empreinte it3 differente : ARRET"; exit 3; }
TP='{"e2_mode": "sam_pression", "trig_share": 0.25, "pression_seuil": 0.6, "pression_bateau": true, "pression_rupture": true}'
python - "$TP" <<'PY'
import sys, json; from ofsi.rl2.d1_verdict import PLAN
assert json.loads(sys.argv[1]) == PLAN["collecte"]["teacher_params"], "ECHEC : parametres du professeur != plan fige : ARRET"
PY
# ---- 1. collecte DAgger
if [ ! -f $M/collect.done ]; then
  say "collecte : debut"; rm -rf data/dagger_e2na_it4
  nice -n 5 python ofsi/rl2/collect_v2.py --maps NorthAmerica --difficulties Medium --bots 20,100 --envs 4 --decisions 60000 --out data/dagger_e2na_it4 --max-steps 2500 --overtime --shard 2000 --seed 715 --teacher e2 --teacher-params "$TP" --student $STUDENT --beta 0.5 2>&1 | grep -v "Constructor total" | tail -3 | tee -a "$LOG"
  touch $M/collect.done; say "collecte : fin"
fi
# ---- 2. BC (recette it3)
if [ ! -f $M/bc.done ]; then
  say "BC : debut"; rm -rf data/agg_e2na_it4; mkdir -p data/agg_e2na_it4
  for f in data/demos_v5/*.npz data/spawn_v5/*.npz data/dagger_spawn_it2/*.npz data/dagger_late_it3/*.npz data/dagger_e2na_it4/*.npz; do ln -s "$(readlink -f $f)" data/agg_e2na_it4/$(basename $f); done
  rm -rf runs/bc_e2na_it4
  nice -n 5 python ofsi/rl2/pretrain.py --method bc --data "data/agg_e2na_it4/*.npz" --out runs/bc_e2na_it4 --epochs 12 --loser-weight 1.0 --ema 0.999 --save-every-epoch --allow-unknown-provenance --patience 4 2>&1 | tail -15 >> "$LOG"
  LAST=$(ls runs/bc_e2na_it4/ckpt_e*.pt | sort | tail -1)
  cp "$LAST" runs/_snap/spawn_it4_last.pt; sha256sum runs/_snap/spawn_it4_last.pt | cut -d" " -f1 > runs/_snap/spawn_it4_last.pt.sha256
  python -c "import sys; sys.path.insert(0, '.'); from ofsi.rl2 import ckpt as C; C.load('runs/_snap/spawn_it4_last.pt', 'cpu'); print('smoke checkpoint it4 OK')" | tee -a "$LOG"
  touch $M/bc.done; say "BC : fin ($LAST)"
fi
# ---- 3. identite technique (issues non affichees)
EV() { nice -n 10 python ofsi/rl2/eval_big.py "$@" --workers 4 2>&1 | grep -E "^deja|ATTENTION|REFUS|Traceback|Error" >> "$LOG" || true; }   # eval_big imprime l'issue de chaque partie : JAMAIS journalisee (progression = lignes du .partial.jsonl)
for B in it4 it3; do
  for r in 1 2; do
    F=$OUT/ident_${B}_$r.json
    [ -f "$F" ] || EV --agent spawngreedy:runs/_snap/spawn_${B}_last.pt --maps NorthAmerica --bots 20 --games 10 --horizon 2500 --seed0 99900000 --out "$F"
  done
  python ofsi/rl2/d1_verdict.py --ident $OUT/ident_${B}_1.json $OUT/ident_${B}_2.json | tee -a "$LOG" || { say "ECHEC identite $B : ARRET"; exit 8; }
done
# ---- 4. evaluation principale
A="--maps NorthAmerica --bots 20,100 --games 540 --horizon 2500 --seed0 99000000"
for B in it4 it3; do
  F=benchmarks/d1_${B}_n1080.json
  [ -f "$F" ] || { say "eval $B : debut"; EV --agent spawngreedy:runs/_snap/spawn_${B}_last.pt $A --out "$F"; say "eval $B : fin"; }
done
# ---- 5. verdict unique
python ofsi/rl2/d1_verdict.py --it4 benchmarks/d1_it4_n1080.json --it3 benchmarks/d1_it3_n1080.json --out $OUT/verdict.json > /dev/null && say "decision ecrite : $OUT/verdict.json" || say "REFUS du verdict (voir d1_verdict.py)"
say "pipeline D1 termine"
