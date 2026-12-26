# SELECTION (graines 72 000 001+, cartes de DEVELOPPEMENT) : professeur v5 (reference) puis modele DAgger agrege (epoque 4, poids EMA), memes 30 parties appariees
export OFSI_OBS=v3 OFSI_FRACS=fine
A="--maps Europe,NorthAmerica,Asia --bots 20,100 --games 5 --horizon 1000 --workers 4 --seed0 72000000"
python ofsi/rl2/eval_big.py --agent teacher5 $A --out benchmarks/sel_v5_n30.json
python ofsi/rl2/eval_big.py --agent runs/bc_v5_dagger1/ckpt_e04.pt $A --out benchmarks/sel_dagger_e04_n30.json
