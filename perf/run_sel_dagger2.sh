# SELECTION seeds 72 000 001+ : checkpoints par epoque du BC dagger2 vs v5 (sel_v5_n30.json deja calcule, memes 30 parties)
export OFSI_OBS=v3 OFSI_FRACS=fine
A="--maps Europe,NorthAmerica,Asia --bots 20,100 --games 5 --horizon 1000 --workers 4 --seed0 72000000"
for e in "$@"; do python ofsi/rl2/eval_big.py --agent runs/bc_v5_dagger2/ckpt_e$e.pt $A --out benchmarks/sel_dagger2_e${e}_n30.json; done
