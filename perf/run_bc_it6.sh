#!/bin/bash
# it6 = recette it5 (BC, loser-weight 1.0, EMA 0.999, patience 4, profil v3/fine/share), depuis zero, sur TOUTES les donnees : agregat it4 + collecte it5 complete (30 taches) + collecte it6 (manifest.json).
# Differences avec it5 : volume de donnees, 24 epoques virtuelles de 5 groupes (~255 k decisions chacune, ~2x les pas d'it5), melange local par groupes, validation 5 % des episodes. docs/PREREGISTRATION_IT6.md
set -e; cd "$(dirname "$0")/.."; source .venv/bin/activate
export PYTHONPATH=. PYTHONUNBUFFERED=1 OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share
O=runs/bc_e2na_it6; LOG=reports/it6/bc_it6.log; mkdir -p reports/it6
if [ ! -f $O/resume.pt ]; then
  rm -rf data/agg_e2na_it6; mkdir -p data/agg_e2na_it6
  for f in data/agg_e2na_it4/*.npz data/dagger_e2na_it5/shard_*.npz data/dagger_e2na_it6/shard_*.npz; do ln -s "$(readlink -f $f)" data/agg_e2na_it6/$(basename $f); done
  (cd data/agg_e2na_it6; ls | sort | while read f; do sha256sum "$f"; done) > reports/it6/donnees.sha256
fi
echo "$(date -u +%FT%TZ) agregat : $(ls data/agg_e2na_it6 | wc -l) fichiers ; reprise=$([ -f $O/resume.pt ] && echo oui || echo non)" >> $LOG
python ofsi/rl2/pretrain.py --method bc --data "data/agg_e2na_it6/*.npz" --out $O --epochs 24 --loser-weight 1.0 --ema 0.999 --save-every-epoch --allow-unknown-provenance --patience 4 --val-frac 0.05 --stream-rows 60000 --stream-groups 5 --resume >> $LOG 2>&1
cp $O/ckpt_latest.pt runs/_snap/spawn_it6_last.pt; sha256sum runs/_snap/spawn_it6_last.pt | cut -d" " -f1 > runs/_snap/spawn_it6_last.pt.sha256
python -c "from ofsi.rl2 import ckpt as C; C.load('runs/_snap/spawn_it6_last.pt', 'cpu'); print('smoke checkpoint it6 OK')" >> $LOG
echo "$(date -u +%FT%TZ) BC it6 TERMINE" >> $LOG
