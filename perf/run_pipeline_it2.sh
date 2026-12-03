#!/bin/bash
# PIPELINE it2 (decodage CORRIGE, OFSI_MASKSTOP=1 par defaut) : recollecte DAgger -> BC -> evaluation appariee sur graines NEUVES 75 000 001+.
# Hypotheses/criteres pre-enregistres (avant tout resultat) :
#  H1 : un eleve entraine sur des etats collectes SANS embargo parasite est >= e08 corrige en survie et en victoires (108 paires) ; critere de succes : survie >= 93/108 (v5) ou victoires >= v5, McNemar apparie ;
#  sinon resultat negatif conserve. Comparaisons : it2 vs v5, it2 vs e08 corrige (memes graines 75 000 001+, horizon 2500). Pas de selection sur les graines finales reservees.
# Reprenable : chaque etape ecrit un marqueur .done ; relancer le script saute les etapes finies (pretrain n'a pas de reprise interne : une etape interrompue repart de zero).
set -e; cd "$(dirname "$0")/.."; . .venv/bin/activate
export PATH=$PWD/tools/node24/node_modules/.bin:$PATH OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share OFSI_MASKSTOP=1
rm -rf vendor/openfront-engine/osi && cp -r adapter vendor/openfront-engine/osi
M=/tmp/ofsi_pipe_it2; mkdir -p $M
STUDENT=runs/_snap/spawn_it1_e08.pt
if [ ! -f $M/collect.done ]; then
  rm -rf data/dagger_spawn_it2
  python ofsi/rl2/collect_v2.py --maps World,Europe,NorthAmerica,Africa,Britannia,Oceania,Iceland,BlackSea,Caucasus,Canada --difficulties Medium --bots 20,50,100,200 --envs 4 --decisions 60000 --out data/dagger_spawn_it2 --max-steps 1000 --overtime --shard 2000 --seed 713 --teacher v5 --student $STUDENT --beta 0.5
  touch $M/collect.done
fi
if [ ! -f $M/bc.done ]; then
  rm -rf data/agg_v5_it5; mkdir -p data/agg_v5_it5
  for f in data/agg_v5_it3/*.npz data/dagger_spawn_it2/*.npz; do ln -s "$(readlink -f $f)" data/agg_v5_it5/$(basename $f); done
  rm -rf runs/bc_v5_spawn_it2
  python ofsi/rl2/pretrain.py --method bc --data "data/agg_v5_it5/*.npz" --out runs/bc_v5_spawn_it2 --epochs 12 --loser-weight 1.0 --ema 0.999 --save-every-epoch --allow-unknown-provenance --patience 4
  touch $M/bc.done
fi
LAST=$(ls runs/bc_v5_spawn_it2/ckpt_e*.pt | sort | tail -1)
cp "$LAST" runs/_snap/spawn_it2_last.pt; sha256sum runs/_snap/spawn_it2_last.pt | cut -d" " -f1 > runs/_snap/spawn_it2_last.pt.sha256
A="--maps Europe,NorthAmerica,Asia --bots 20,100 --games 18 --horizon 2500 --workers 4 --seed0 75000000"
[ -f benchmarks/sel75_it2_n108.json ] || python ofsi/rl2/eval_big.py --agent spawngreedy:runs/_snap/spawn_it2_last.pt $A --out benchmarks/sel75_it2_n108.json
[ -f benchmarks/sel75_v5_n108.json ] || python ofsi/rl2/eval_big.py --agent teacher5 $A --out benchmarks/sel75_v5_n108.json
[ -f benchmarks/sel75_e08_n108.json ] || python ofsi/rl2/eval_big.py --agent spawngreedy:runs/_snap/spawn_it1_e08.pt $A --out benchmarks/sel75_e08_n108.json
{ python ofsi/rl2/compare_big.py --mde 0.10 benchmarks/sel75_v5_n108.json benchmarks/sel75_it2_n108.json; python ofsi/rl2/compare_big.py --mde 0.10 benchmarks/sel75_e08_n108.json benchmarks/sel75_it2_n108.json; python ofsi/rl2/compare_big.py --mde 0.10 benchmarks/sel75_v5_n108.json benchmarks/sel75_e08_n108.json; } > reports/pipeline_it2_compare.txt 2>&1
touch $M/all.done
