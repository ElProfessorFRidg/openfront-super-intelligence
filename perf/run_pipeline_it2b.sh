#!/bin/bash
# BRAS PROPRE it2b (recommandation de l'audit R&D STR-075/076, P2) : BC sur demos_v5 + etats d'apparition + DAgger it2 CORRIGE uniquement
# (SANS dagger_v5_it1/it2 ni dagger_spawn_it1, collectes avec un decodage a l'embargo parasite). Meme recette BC, memes graines d'evaluation 75 000 001+ que it2.
# Hypotheses pre-enregistrees : H1b : survie ET victoires de it2b >= v5 (co-primaires, Holm sur {it2, it2b}) ; sinon negatif conserve. Attend la fin du pipeline it2.
set -e; cd "$(dirname "$0")/.."; . .venv/bin/activate
export PATH=$PWD/tools/node24/node_modules/.bin:$PATH OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share OFSI_MASKSTOP=1
while [ ! -f /tmp/ofsi_pipe_it2/all.done ]; do sleep 120; done
M=/tmp/ofsi_pipe_it2b; mkdir -p $M
if [ ! -f $M/bc.done ]; then
  rm -rf data/agg_v5_it5b; mkdir -p data/agg_v5_it5b
  for f in data/demos_v5/*.npz data/spawn_v5/*.npz data/dagger_spawn_it2/*.npz; do ln -s "$(readlink -f $f)" data/agg_v5_it5b/$(basename $f); done
  rm -rf runs/bc_v5_spawn_it2b
  python ofsi/rl2/pretrain.py --method bc --data "data/agg_v5_it5b/*.npz" --out runs/bc_v5_spawn_it2b --epochs 12 --loser-weight 1.0 --ema 0.999 --save-every-epoch --allow-unknown-provenance --patience 4
  touch $M/bc.done
fi
LAST=$(ls runs/bc_v5_spawn_it2b/ckpt_e*.pt | sort | tail -1)
cp "$LAST" runs/_snap/spawn_it2b_last.pt; sha256sum runs/_snap/spawn_it2b_last.pt | cut -d" " -f1 > runs/_snap/spawn_it2b_last.pt.sha256
A="--maps Europe,NorthAmerica,Asia --bots 20,100 --games 18 --horizon 2500 --workers 4 --seed0 75000000"
[ -f benchmarks/sel75_it2b_n108.json ] || python ofsi/rl2/eval_big.py --agent spawngreedy:runs/_snap/spawn_it2b_last.pt $A --out benchmarks/sel75_it2b_n108.json
{ python ofsi/rl2/compare_big.py --mde 0.10 benchmarks/sel75_v5_n108.json benchmarks/sel75_it2b_n108.json; python ofsi/rl2/compare_big.py --mde 0.10 benchmarks/sel75_it2_n108.json benchmarks/sel75_it2b_n108.json; python ofsi/rl2/compare_big.py --mde 0.10 benchmarks/sel75_e08_n108.json benchmarks/sel75_it2b_n108.json; } > reports/pipeline_it2b_compare.txt 2>&1
touch $M/all.done
