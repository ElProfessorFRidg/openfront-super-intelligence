# Ratio de troupes dynamique (v5) contre v2 : MEMES 18 parties appariees (horizon 1000, graines 41 000 001+)
export OFSI_OBS=v3
A="--maps Europe,NorthAmerica,Asia --bots 20,100 --games 3 --horizon 1000 --workers 3 --seed0 41000000"
python ofsi/rl2/eval_big.py --agent teacher5 $A --out benchmarks/t5_dynall.json
python ofsi/rl2/eval_big.py --agent 'teacher5:{"player_mode":"fixed","boat_mode":"fixed"}' $A --out benchmarks/t5_neutral_only.json
python ofsi/rl2/eval_big.py --agent 'teacher5:{"neutral_mode":"fixed","boat_mode":"fixed"}' $A --out benchmarks/t5_player_only.json
