#!/bin/bash
# Rejeux du diagnostic des revenus (lecture seule). 2 processus lourds au plus ; saute les sorties existantes.
# Usage (depuis la racine du worktree) : . .venv/bin/activate; export PATH=$PWD/tools/node24/node_modules/.bin:$PATH OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share; . reports/diag_morts/env.sh; bash ofsi/rl2/run_revenus.sh [HORIZON] [cf]   (cf = contrefactuel spawn-only)
HZ=${1:-400}; MODE=${2:-}; OUT=reports/diag_revenus/runs; mkdir -p $OUT
python ofsi/rl2/diag_revenus_jobs.py $MODE | xargs -P 2 -L 1 bash -c '[ -s "'$OUT'/$3" ] && { echo "deja $3"; exit 0; }; if [ "$0" = "-" ]; then E=""; else E="$0"; fi; env $E python ofsi/rl2/diag_revenus.py --agent "$1" --id "$2" --horizon '$HZ' --out "'$OUT'/$3" "${@:4}" 2>&1 | tail -n 1'
