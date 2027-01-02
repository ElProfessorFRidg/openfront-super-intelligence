# SELECTION seeds 72 000 001+ : TeacherV6 (v5 + placement deterministe City/Factory sur tuile interieure) vs v5 (sel_v5_n30.json deja calcule, memes 30 parties)
export OFSI_OBS=v3 OFSI_FRACS=fine
A="--maps Europe,NorthAmerica,Asia --bots 20,100 --games 5 --horizon 1000 --workers 4 --seed0 72000000"
python ofsi/rl2/eval_big.py --agent teacher6 $A --out benchmarks/sel_teacher6_interior_n30.json
