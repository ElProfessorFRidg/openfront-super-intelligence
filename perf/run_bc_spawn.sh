# BC v5 sur agregat it2 + ETATS D'APPARITION (3000 etats etiquetes v5, cartes d'entrainement, graines spawn*) sur-echantillonnes x5 ; MEME recette que bc_v5_dagger3.
export OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share
rm -rf data/agg_v5_it3; mkdir -p data/agg_v5_it3
for f in data/agg_v5_it2/*.npz; do ln -s "$(readlink -f $f)" data/agg_v5_it3/$(basename $f); done
for i in 1 2 3 4 5; do ln -s "$(readlink -f data/spawn_v5/spawn_shard_0000.npz)" data/agg_v5_it3/spawn_x$i.npz; done
python ofsi/rl2/pretrain.py --method bc --data "data/agg_v5_it3/*.npz" --out runs/bc_v5_spawn --epochs 12 --loser-weight 1.0 --ema 0.999 --save-every-epoch --allow-unknown-provenance --patience 4
