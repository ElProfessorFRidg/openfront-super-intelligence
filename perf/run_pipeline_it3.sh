#!/bin/bash
# PIPELINE it3 (pre-enregistre : docs/PREREGISTRATION_IT3.md) : collecte DAgger LONGUE (max_steps 2500, SANS Asia : carte tenue a l ecart, eleve it2b) -> BC -> evaluation appariee 270 parties sur graines NEUVES 78 000 001+ (it3, it2b, v5).
# Reprenable : marqueurs .done ; eval_resume reprend les parties deja jouees ; pretrain sans reprise interne.
set -e; cd "$(dirname "$0")/.."; . .venv/bin/activate
export PATH=$PWD/tools/node24/node_modules/.bin:$PATH OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share
rm -rf vendor/openfront-engine/osi && cp -r adapter vendor/openfront-engine/osi
M=/tmp/ofsi_pipe_it3; mkdir -p $M
STUDENT=runs/_snap/spawn_it2b_last.pt
python - <<PY
import sys; sys.path.insert(0, "."); from ofsi.rl2 import ckpt as C; C.load("$STUDENT", "cpu"); print("smoke checkpoint eleve OK")
PY
if [ ! -f $M/collect.done ]; then
  rm -rf data/dagger_late_it3
  python ofsi/rl2/collect_v2.py --maps World,Europe,NorthAmerica,Africa,Britannia,Oceania,Iceland,BlackSea,Caucasus,Canada --difficulties Medium --bots 20,50,100,200 --envs 4 --decisions 60000 --out data/dagger_late_it3 --max-steps 2500 --overtime --shard 2000 --seed 714 --teacher v5 --student $STUDENT --beta 0.5
  touch $M/collect.done
fi
if [ ! -f $M/bc.done ]; then
  rm -rf data/agg_v5_it6; mkdir -p data/agg_v5_it6
  for f in data/demos_v5/*.npz data/spawn_v5/*.npz data/dagger_spawn_it2/*.npz data/dagger_late_it3/*.npz; do ln -s "$(readlink -f $f)" data/agg_v5_it6/$(basename $f); done
  rm -rf runs/bc_v5_spawn_it3
  python ofsi/rl2/pretrain.py --method bc --data "data/agg_v5_it6/*.npz" --out runs/bc_v5_spawn_it3 --epochs 12 --loser-weight 1.0 --ema 0.999 --save-every-epoch --allow-unknown-provenance --patience 4
  touch $M/bc.done
fi
LAST=$(ls runs/bc_v5_spawn_it3/ckpt_e*.pt | sort | tail -1)
cp "$LAST" runs/_snap/spawn_it3_last.pt; sha256sum runs/_snap/spawn_it3_last.pt | cut -d" " -f1 > runs/_snap/spawn_it3_last.pt.sha256
python - <<PY
import sys; sys.path.insert(0, "."); from ofsi.rl2 import ckpt as C; C.load("runs/_snap/spawn_it3_last.pt", "cpu"); print("smoke checkpoint it3 OK")
PY
A="--maps Europe,NorthAmerica,Asia --bots 20,100 --games 45 --horizon 2500 --workers 4 --seed0 78000000"
[ -f benchmarks/sel78_it3_n270.json ] || python ofsi/rl2/eval_big.py --agent spawngreedy:runs/_snap/spawn_it3_last.pt $A --out benchmarks/sel78_it3_n270.json
[ -f benchmarks/sel78_it2b_n270.json ] || python ofsi/rl2/eval_big.py --agent spawngreedy:runs/_snap/spawn_it2b_last.pt $A --out benchmarks/sel78_it2b_n270.json
[ -f benchmarks/sel78_v5_n270.json ] || python ofsi/rl2/eval_big.py --agent teacher5 $A --out benchmarks/sel78_v5_n270.json
{ python ofsi/rl2/compare_big.py --mde 0.10 benchmarks/sel78_it2b_n270.json benchmarks/sel78_it3_n270.json; python ofsi/rl2/compare_big.py --mde 0.10 benchmarks/sel78_v5_n270.json benchmarks/sel78_it3_n270.json; } > reports/pipeline_it3_compare.txt 2>&1
touch $M/all.done
