#!/bin/bash
# Sonde courte (lecture seule) : les 8 premieres decisions des 30 parties de selection (graines 72 000 001-030, deja consommees ; ni carte reservee ni graine >= 82 000 001) pour un checkpoint,
# afin de compter dans combien de parties la decision d'apparition emet EMBARGO_ALL_ON. 2 processus au plus ; saute les sorties existantes.
# Usage (depuis la racine du worktree, environnement comme run_revenus.sh) : bash ofsi/rl2/run_revenus_probe.sh <nom> <agent>   ex. e08 spawngreedy:runs/_snap/spawn_it1_e08.pt
NOM=$1; AG=$2; OUT=reports/diag_revenus/probe_apparition; mkdir -p $OUT
seq 1 30 | xargs -P 2 -I{} bash -c '[ -s "'$OUT'/'$NOM'_{}.json" ] && exit 0; python ofsi/rl2/diag_revenus.py --agent "'$AG'" --id {} --horizon 8 --world-every 0 --out "'$OUT'/'$NOM'_{}.json" 2>&1 | tail -n 1'
