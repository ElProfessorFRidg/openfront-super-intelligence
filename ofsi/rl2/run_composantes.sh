#!/bin/bash
# Lance les rejeux du contrefactuel par composante (docs/DIAGNOSTIC_COMPOSANTES.md) : 2 processus lourds au plus ; saute les sorties deja presentes.
# Usage : bash ofsi/rl2/run_composantes.sh [bras...]   (defaut : ctrl capped cap5 hold city all)
cd "$(dirname "$0")/../.." || exit 1
. reports/diag_morts/env.sh; export PATH=$PWD/tools/node24/node_modules/.bin:$PATH
OUT=reports/diag_composantes/runs; mkdir -p $OUT
ARMS=${@:-ctrl capped cap5 hold city all}
# id:K1:horizon (horizon = decisions de la mort d'origine d'e08 + 150)
IDS="19:93:293 20:327:527 11:250:567 12:428:628 17:512:712"
for arm in $ARMS; do for s in 1 2 3; do for j in $IDS; do IFS=: read i k h <<<"$j"; echo "$i $k $h $arm $s"; done; done; done |
xargs -P 2 -L 1 bash -c 'f='"$OUT"'/c_$0_k$1_$3_s$4.json.gz; [ -s "$f" ] && { echo "deja $f"; exit 0; }; '"$P"' ofsi/rl2/diag_composantes.py --id $0 --k1 $1 --horizon $2 --arm $3 --seed $4 --out "$f" 2>&1 | tail -n 1'
