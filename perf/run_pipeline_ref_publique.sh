#!/bin/bash
# COMPARAISON PRE-ENREGISTREE avec la reference publique josh-freeman v19b (docs/PREREGISTRATION_REF_PUBLIQUE.md, plan reports/plan_ref_publique.json).
# 3 bras x 2 strates x (90 | 180) parties, graines bg94000001-090 et bg94100001-180. Reprenable (eval_resume) ; marqueur .done.
# NE PAS LANCER avant : fin d'E1/E3 + fusion des branches + commit du plan et du verificateur (ordre du pre-enregistrement, section 5).
set -euo pipefail; cd "$(dirname "$0")/.."; . .venv/bin/activate
export PATH=$PWD/tools/node24/node_modules/.bin:$PATH OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share PYTHONPATH=.
if pgrep -f "ofsi/rl2/eval_(big|e1e3).py|e2_eval.py" >/dev/null; then echo "ARRET : une autre evaluation tourne"; exit 5; fi
if [ -n "$(git status --porcelain -- ofsi adapter)" ]; then echo "ARRET : arbre modifie sous ofsi/ ou adapter/ (git_dirty refuse par le verificateur)"; exit 6; fi
# l'adaptateur du depot doit etre celui installe dans le moteur (identite commune aux 3 bras)
rm -rf vendor/openfront-engine/osi && cp -r adapter vendor/openfront-engine/osi
python - <<'PY'
import sys; sys.path.insert(0, "."); from ofsi.rl2.league import make_agent
make_agent("ext:alphafront:v19b", seed=0); print("reference ext:alphafront:v19b chargee (SHA verifie)")
from ofsi.rl2 import ckpt as C; C.load("runs/_snap/spawn_it2b_last.pt", "cpu"); print("it2b OK")
PY
SREF="--maps World --bots 2 --nations disabled --difficulties Easy --games 90 --horizon 2500 --workers 4 --seed0 94000000"
SOFS="--maps Europe,NorthAmerica,Asia --bots 20,100 --difficulties Medium --games 30 --horizon 2500 --workers 4 --seed0 94100000"
for pair in "ref:ext:alphafront:v19b" "v5:teacher5" "it2b:spawngreedy:runs/_snap/spawn_it2b_last.pt"; do
  tag=${pair%%:*}; ag=${pair#*:}
  [ -f benchmarks/ref94_${tag}_sref_n90.json ] || python ofsi/rl2/eval_big.py --agent "$ag" $SREF --out benchmarks/ref94_${tag}_sref_n90.json
  [ -f benchmarks/ref94_${tag}_sofsi_n180.json ] || python ofsi/rl2/eval_big.py --agent "$ag" $SOFS --out benchmarks/ref94_${tag}_sofsi_n180.json
done
touch benchmarks/ref94.done
echo "Verdict UNIQUE : python ofsi/ext/ref_verdict.py --ref benchmarks/ref94_ref_*.json --p1 benchmarks/ref94_v5_*.json --p2 benchmarks/ref94_it2b_*.json --out reports/ref_publique_verdict.json"
