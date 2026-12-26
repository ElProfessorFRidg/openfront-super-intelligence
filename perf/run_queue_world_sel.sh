# FILE D'ATTENTE (STR-038) : des que l'entrainement dagger3 libere le CPU : (1) pilote World Medium (carte officielle) v5 / dagger2-e11 / dagger3-final, graines de DEVELOPPEMENT 73 000 001+ (ni GiantWorldMap, ni 82 000 001+) ; (2) selection dagger3 sur les 30 parties 72 000 001+.
while pgrep -f pretrain.py >/dev/null; do sleep 20; done
export OFSI_OBS=v3 OFSI_FRACS=fine
W="--maps World --bots 20,100 --games 3 --horizon 1000 --workers 4 --seed0 73000000"
python ofsi/rl2/eval_big.py --agent teacher5 $W --out benchmarks/world_v5_n6.json
python ofsi/rl2/eval_big.py --agent runs/bc_v5_dagger2/ckpt_e11.pt $W --out benchmarks/world_dagger2_e11_n6.json
python ofsi/rl2/eval_big.py --agent runs/bc_v5_dagger3/ckpt_latest.pt $W --out benchmarks/world_dagger3_latest_n6.json
A="--maps Europe,NorthAmerica,Asia --bots 20,100 --games 5 --horizon 1000 --workers 4 --seed0 72000000"
python ofsi/rl2/eval_big.py --agent runs/bc_v5_dagger3/ckpt_latest.pt $A --out benchmarks/sel_dagger3_latest_n30.json
