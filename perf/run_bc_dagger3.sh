# BC sur agregat v5 + DAgger it1 + DAgger it2 (eleve e11) ; MEME recette que bc_v5_dagger2 (seule la quantite de donnees change : 77 453 -> 107 736 decisions)
export OFSI_OBS=v3 OFSI_FRACS=fine
python ofsi/rl2/pretrain.py --method bc --data "data/agg_v5_it2/*.npz" --out runs/bc_v5_dagger3 --epochs 12 --loser-weight 1.0 --ema 0.999 --save-every-epoch --allow-unknown-provenance --patience 4
