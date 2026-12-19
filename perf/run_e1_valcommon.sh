# e1 : decodage glouton vs echantillonne sur v3b (memes 16 parties) ; puis collecte du jeu de validation COMMUN (jamais vu par aucun modele)
export OFSI_OBS=v3
python ofsi/rl2/eval_big.py --agent greedy:runs/bc_real_v3b/ckpt_latest.pt --maps Asia,SouthAmerica --bots 20,100 --games 4 --horizon 600 --workers 4 --out benchmarks/holdout_bc_real_v3b_greedy.json
python ofsi/rl2/collect_v2.py --maps Asia,SouthAmerica,World,Europe,Africa --difficulties Medium --bots 20,100 --envs 4 --decisions 14000 --max-steps 600 --overtime --eps 0.05 --out data/val_common_v3 --seed 90001
