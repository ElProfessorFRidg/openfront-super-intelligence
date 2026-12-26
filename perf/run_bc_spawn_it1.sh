# BC v5 spawn-aware sur agregat it3 (it2 + etats d'apparition x5) + DAgger SPAWN it1 (eleve bc_v5_spawn e07, beta 0.5, seed 712). MEME recette que bc_v5_spawn (seule la quantite de donnees change).
export OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share
rm -rf data/agg_v5_it4; mkdir -p data/agg_v5_it4
for f in data/agg_v5_it3/*.npz data/dagger_spawn_it1/*.npz; do ln -s "$(readlink -f $f)" data/agg_v5_it4/$(basename $f); done
python ofsi/rl2/pretrain.py --method bc --data "data/agg_v5_it4/*.npz" --out runs/bc_v5_spawn_it1 --epochs 12 --loser-weight 1.0 --ema 0.999 --save-every-epoch --allow-unknown-provenance --patience 4
