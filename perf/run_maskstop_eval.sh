#!/bin/bash
# Reevaluation d'e08 AVEC le correctif de decodage a l'apparition (OFSI_MASKSTOP=1) sur des graines NEUVES 74 000 001+ (selection ; non consommees avant),
# 108 parties appariees (3 cartes x 2 tailles x 18), horizon 2500 ; v5 (teacher5) et e08 en decodage legacy (OFSI_MASKSTOP=0) sur les MEMES graines.
set -e; cd "$(dirname "$0")/.."; . .venv/bin/activate
export PATH=$PWD/tools/node24/node_modules/.bin:$PATH OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share
rm -rf vendor/openfront-engine/osi && cp -r adapter vendor/openfront-engine/osi
A="--maps Europe,NorthAmerica,Asia --bots 20,100 --games 18 --horizon 2500 --workers 4 --seed0 74000000"
E=runs/_snap/spawn_it1_e08.pt
OFSI_MASKSTOP=1 python ofsi/rl2/eval_big.py --agent spawngreedy:$E $A --out benchmarks/sel74_e08_maskstop1_n108.json
python ofsi/rl2/eval_big.py --agent teacher5 $A --out benchmarks/sel74_v5_n108.json
OFSI_MASKSTOP=0 python ofsi/rl2/eval_big.py --agent spawngreedy:$E $A --out benchmarks/sel74_e08_maskstop0_n108.json
