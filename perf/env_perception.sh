#!/usr/bin/env bash
# Environnement du pilote perception sv5 (lot 2, STR-089/090). A lancer depuis le worktree : bash perf/env_perception.sh <commande...>
# Moteur PRIVE : /home/user/engine_perception (copie complete du moteur du depot principal + adapter/{daemon,spawnview}.mts installes) ;
# le vendor du depot principal n'est JAMAIS lu en ecriture ni modifie (evaluation E1/E3 en cours).
set -euo pipefail
WT="$(cd "$(dirname "$0")/.." && pwd)"
MAIN=/home/user/openfront-super-intelligence
ENGINE=/home/user/engine_perception
[ "$(readlink -f "$WT/vendor/openfront-engine")" = "$ENGINE" ] || { echo "vendor/openfront-engine doit pointer sur $ENGINE" >&2; exit 2; }
cd "$WT"
export PATH="$MAIN/tools/node24/node_modules/.bin:$PATH"
export OFSI_NODE="$MAIN/tools/node24/node_modules/node/bin/node"
export TSX_TSCONFIG_PATH="$ENGINE/tsconfig.json"
export OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2
export PYTHONPATH="$WT"
exec nice -n 19 "$MAIN/.venv/bin/python" "$@"
