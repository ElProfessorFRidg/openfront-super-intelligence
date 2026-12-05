# PARTIES COMPLETES (STR-041) : World Medium, 20 et 100 bots, memes graines de developpement que le pilote (73 000 001+), garde de securite 10 000 decisions (≈ 200 000 ticks) ; une partie non terminee a la garde est rapportee CENSUREE, jamais comptee comme victoire. S'execute apres la campagne a horizon 2500.
while pgrep -f run_long_horizon >/dev/null; do sleep 60; done
export OFSI_OBS=v3 OFSI_FRACS=fine
W="--maps World --bots 20,100 --games 3 --horizon 10000 --workers 4 --seed0 73000000"
python ofsi/rl2/eval_big.py --agent teacher5 $W --out benchmarks/worldfull_v5_n6.json
python ofsi/rl2/eval_big.py --agent runs/real_v3_ppo_d3/ckpt_latest.pt $W --out benchmarks/worldfull_ppo_d3_n6.json
python ofsi/rl2/eval_big.py --agent runs/bc_v5_dagger3/ckpt_latest.pt $W --out benchmarks/worldfull_dagger3_n6.json
