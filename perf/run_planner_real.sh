# Recherche (planificateur hierarchique a budget) au-dessus du professeur v2 sur les MEMES 18 parties reelles (horizon 1000) : budget 2500 decisions simulees par partie
export OFSI_OBS=v3
A="--maps Europe,NorthAmerica,Asia --bots 20,100 --games 3 --horizon 1000 --workers 4 --seed0 41000000"
python ofsi/rl2/eval_big.py --agent 'hier:{"pl":{"budget":2500,"deep_every":25,"H_deep":30,"H_tac":15,"margin":0.05}}' $A --out benchmarks/planner_hier_b2500.json
