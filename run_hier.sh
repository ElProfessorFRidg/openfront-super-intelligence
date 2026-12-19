#!/bin/bash
# Valeur ajoutee de la planification hierarchique a budget. Protocole : docs/JOURNAL.md 2026-12-01. Memes 24 parties Medium que plan_*_none (seed0 1 000 000, per 2). Reprenable.
cd "$(dirname "$0")"; . .venv/bin/activate; export PATH=$PWD/tools/node24/node_modules/.bin:$PATH
P='{"ally_mode":"none"}'
nice -n 5 python ofsi/rl2/eval_planner.py --arm hier --params "$P" --budget 6000 --deep-every 12 --tac-thresh 0.3 --workers 4 --out benchmarks/hier_C_budget6000.json > hier_C.log 2>&1
nice -n 5 python ofsi/rl2/eval_planner.py --arm hier --params "$P" --deep-every 12 --tac-thresh 0.3 --workers 4 --out benchmarks/hier_D_nobudget.json > hier_D.log 2>&1
nice -n 5 python ofsi/rl2/eval_planner.py --arm planner --params "$P" --every 8 --workers 4 --out benchmarks/hier_B_flat_rerun.json > hier_B.log 2>&1
echo FIN > hier.done
