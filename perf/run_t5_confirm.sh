# Confirmation v5 vs v2 : 66 parties appariees sur GRAINES NEUVES (62 000 001+), cartes de developpement, horizon 1000 ; protocole fixe AVANT lancement (journal 2026-11-30)
export OFSI_OBS=v3
A="--maps Europe,NorthAmerica,Asia --bots 20,100 --games 11 --horizon 1000 --workers 3 --seed0 62000000"
python ofsi/rl2/eval_big.py --agent teacher $A --out benchmarks/confirm_v2_n66.json
python ofsi/rl2/eval_big.py --agent teacher5 $A --out benchmarks/confirm_v5_n66.json
