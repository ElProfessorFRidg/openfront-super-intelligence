#!/bin/bash
# EVALUATION H6 (pre-enregistree : docs/PREREGISTRATION_H6.md) : PPO ancre depuis it2b (u782) vs it2b, 270 parties appariees, graines 90 000 001+.
# Reprenable : eval_resume reprend les parties deja jouees ; marqueur .done.
set -e; cd "$(dirname "$0")/.."; . .venv/bin/activate
export PATH=$PWD/tools/node24/node_modules/.bin:$PATH OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share
# ADAPTATEUR FIGE : H6 est evalue avec l'adaptateur du commit 7bd535e (pre-enregistrement) ; adapter/ peut evoluer (E1/E3, E2) sans changer l'identite de H6.
AD=/tmp/adapter_h6; rm -rf $AD; mkdir -p $AD; git archive 7bd535e adapter | tar -x -C $AD
rm -rf vendor/openfront-engine/osi && cp -r $AD/adapter vendor/openfront-engine/osi
M=/tmp/ofsi_pipe_h6; mkdir -p $M
python - <<PY
import sys; sys.path.insert(0, "."); from ofsi.rl2 import ckpt as C; C.load("runs/_snap/ppo_it2b_local_u782.pt", "cpu"); C.load("runs/_snap/spawn_it2b_last.pt", "cpu"); print("smoke checkpoints OK")
PY
A="--maps Europe,NorthAmerica,Asia --bots 20,100 --games 45 --horizon 2500 --workers 4 --seed0 90000000"
[ -f benchmarks/sel90_ppo_n270.json ] || python ofsi/rl2/eval_big.py --agent spawngreedy:runs/_snap/ppo_it2b_local_u782.pt $A --out benchmarks/sel90_ppo_n270.json
[ -f benchmarks/sel90_it2b_n270.json ] || python ofsi/rl2/eval_big.py --agent spawngreedy:runs/_snap/spawn_it2b_last.pt $A --out benchmarks/sel90_it2b_n270.json
touch $M/all.done
