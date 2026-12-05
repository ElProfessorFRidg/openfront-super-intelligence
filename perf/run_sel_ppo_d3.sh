# SELECTION seeds 72 000 001+ : PPO ancre depuis dagger3 (ckpt_latest final) vs v5 (sel_v5_n30.json) et vs dagger3 (sel_dagger3_latest_n30.json), memes 30 parties
export OFSI_OBS=v3 OFSI_FRACS=fine
A="--maps Europe,NorthAmerica,Asia --bots 20,100 --games 5 --horizon 1000 --workers 4 --seed0 72000000"
python ofsi/rl2/eval_big.py --agent runs/real_v3_ppo_d3/ckpt_latest.pt $A --out benchmarks/sel_ppo_d3_n30.json
