# Ablation : memes donnees (57 458 decisions = demos_real_v3 + demos_real_v3b)/hyperparametres que bc_real_v3b ; SEUL le poids des parties perdantes change (0,3 -> 0)
export OFSI_OBS=v3
python ofsi/rl2/pretrain.py --method bc --data "data/demos_real_v3ab/*.npz" --out runs/bc_real_v3b_lw0 --epochs 25 --loser-weight 0.0 --patience 3
python ofsi/rl2/eval_big.py --agent runs/bc_real_v3b_lw0/ckpt_latest.pt --maps Asia,SouthAmerica --bots 20,100 --games 4 --horizon 600 --workers 4 --out benchmarks/holdout_bc_real_v3b_lw0.json
