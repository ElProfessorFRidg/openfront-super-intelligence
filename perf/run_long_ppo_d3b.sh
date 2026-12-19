# HORIZON 2500, memes 30 parties de selection (72 000 001+) : PPO d3b (faconnage actualise, graine 1, ckpt_latest final). Comparaison apparie ensuite vs long_v5 / long_ppo_d3 / long_dagger3.
export OFSI_OBS=v3 OFSI_FRACS=fine
A="--maps Europe,NorthAmerica,Asia --bots 20,100 --games 5 --horizon 2500 --workers 4 --seed0 72000000"
python ofsi/rl2/eval_big.py --agent runs/real_v3_ppo_d3b/ckpt_latest.pt $A --out benchmarks/long_ppo_d3b_n30.json
