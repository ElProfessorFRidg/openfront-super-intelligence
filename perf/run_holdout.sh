export OFSI_OBS=v3
python ofsi/rl2/eval_big.py --agent runs/bc_real_v3/ckpt_latest.pt --maps Asia,SouthAmerica --bots 20,100 --games 4 --horizon 600 --workers 3 --out benchmarks/holdout_bc_real_v3.json
python ofsi/rl2/eval_big.py --agent teacher --maps Asia,SouthAmerica --bots 20,100 --games 4 --horizon 600 --workers 3 --out benchmarks/holdout_teacher.json
