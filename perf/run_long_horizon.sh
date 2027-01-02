# HORIZON PROLONGE (STR-039) : memes 30 parties de selection (72 000 001+) a horizon 2500 pas pour resoudre les censures : v5 (reference) puis PPO d3 puis dagger3. La victoire officielle est l'arbitre.
export OFSI_OBS=v3 OFSI_FRACS=fine
A="--maps Europe,NorthAmerica,Asia --bots 20,100 --games 5 --horizon 2500 --workers 4 --seed0 72000000"
python ofsi/rl2/eval_big.py --agent teacher5 $A --out benchmarks/long_v5_n30.json
python ofsi/rl2/eval_big.py --agent runs/real_v3_ppo_d3/ckpt_latest.pt $A --out benchmarks/long_ppo_d3_n30.json
python ofsi/rl2/eval_big.py --agent runs/bc_v5_dagger3/ckpt_latest.pt $A --out benchmarks/long_dagger3_n30.json
