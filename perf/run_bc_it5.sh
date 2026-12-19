#!/bin/bash
# it5 = recette it4 inchangee (BC 12 epoques, loser-weight 1.0, EMA 0.999, patience 4) sur agregat it4 + collecte DAgger it5
# (eleve it4, beta 0.5, professeur sam_pression complet, NorthAmerica 20/100 bots). La collecte complete (30 taches, 312 k decisions, 17,7 Go
# decompresses avec l agregat it4) depasse la RAM (15,7 Go) : SOUS-ENSEMBLE deterministe = les 8 premieres graines (716-723 ; 12 graines = manque de memoire en cours d epoque, 19/12 18:45),
# choix par numero de graine, sans regarder aucune issue). Le reste (724-745) est garde pour it6 / une machine a plus de RAM.
# pipefail : sans lui, un plantage de pretrain.py est masque par grep (statut 0) et le script copie une epoque intermediaire comme checkpoint final
set -eo pipefail; cd "$(dirname "$0")/.."; source .venv/bin/activate 2>/dev/null || true
export PYTHONPATH=. PYTHONUNBUFFERED=1 OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share  # profil d it4 (identique a D1/D2)
LOG=reports/it5/bc_it5.log; mkdir -p reports/it5
rm -rf data/agg_e2na_it5; mkdir -p data/agg_e2na_it5
for f in data/agg_e2na_it4/*.npz $(ls data/dagger_e2na_it5/shard_7{16..23}_*.npz); do ln -s "$(readlink -f $f)" data/agg_e2na_it5/$(basename $f); done
echo "$(date -u +%FT%TZ) agregat : $(ls data/agg_e2na_it5 | wc -l) fichiers" | tee -a $LOG
[ -f runs/bc_e2na_it5/resume.pt ] && echo "$(date -u +%FT%TZ) reprise (resume.pt present)" | tee -a $LOG || rm -rf runs/bc_e2na_it5
nice -n 5 python ofsi/rl2/pretrain.py --method bc --data "data/agg_e2na_it5/*.npz" --out runs/bc_e2na_it5 --epochs 12 --loser-weight 1.0 --ema 0.999 --save-every-epoch --allow-unknown-provenance --patience 4 --resume 2>&1 | grep --line-buffered -v "Constructor total" >> $LOG
LAST=$(ls runs/bc_e2na_it5/ckpt_e*.pt | sort | tail -1)
cp "$LAST" runs/_snap/spawn_it5_last.pt; sha256sum runs/_snap/spawn_it5_last.pt | cut -d" " -f1 > runs/_snap/spawn_it5_last.pt.sha256
python -c "import sys; sys.path.insert(0, '.'); from ofsi.rl2 import ckpt as C; C.load('runs/_snap/spawn_it5_last.pt', 'cpu'); print('smoke checkpoint it5 OK')" | tee -a $LOG
echo "$(date -u +%FT%TZ) BC it5 TERMINE : $LAST" | tee -a $LOG
