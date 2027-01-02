# BC sur agregat v5 + DAgger it1 ; les etiquettes viennent toujours du professeur v5 => pas de ponderation par l'issue (loser-weight 1.0) ; ckpt par epoque pour selection sur la FORCE
export OFSI_OBS=v3 OFSI_FRACS=fine
python ofsi/rl2/pretrain.py --method bc --data "data/agg_v5_it1/*.npz" --out runs/bc_v5_dagger2 --epochs 12 --loser-weight 1.0 --ema 0.999 --save-every-epoch --allow-unknown-provenance --patience 4
