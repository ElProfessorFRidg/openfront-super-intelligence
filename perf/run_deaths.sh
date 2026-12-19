# Causes d'elimination : professeur v2, professeur v4 (tous modules) et modele v3b sur les MEMES parties (traces des 14 derniers pas)
export OFSI_OBS=v3
A="--maps Europe,NorthAmerica,Asia --bots 20,100 --games 3 --horizon 1000 --workers 4 --seed0 41000000"
python ofsi/rl2/eval_big.py --agent teacher $A --out benchmarks/deaths_teacher_v2.json
python ofsi/rl2/eval_big.py --agent teacher4 $A --out benchmarks/deaths_teacher_v4.json
python ofsi/rl2/eval_big.py --agent runs/bc_real_v3b/ckpt_latest.pt $A --out benchmarks/deaths_bc_v3b.json
