# Criblage du professeur v4 : MEMES 8 parties (Europe/NorthAmerica, 20 bots, horizon 1000, graines identiques), appariees par _id
export OFSI_OBS=v3
A="--maps Europe,NorthAmerica --bots 20 --games 4 --horizon 1000 --workers 4"
python ofsi/rl2/eval_big.py --agent teacher $A --out benchmarks/t4screen_v2.json
python ofsi/rl2/eval_big.py --agent teacher4 $A --out benchmarks/t4screen_all_fixed.json
