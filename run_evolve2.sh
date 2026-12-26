#!/bin/bash
# Evolution v2 du professeur (96 parties/eval, confirmation en deux temps) puis test final 192 parties neuves. Protocole : docs/JOURNAL.md 2026-11-30. Reprenable (gens.jsonl).
cd "$(dirname "$0")"; . .venv/bin/activate; export PATH=$PWD/tools/node24/node_modules/.bin:$PATH; export OFSI_EVOLVE=$PWD/runs/_evolve2
nice -n 5 python ofsi/rl2/evolve.py --gens 6 --lam 5 --workers 4 --per 8 --seed0 20000000 --confirm --confirm-seed0 30000000 > evolve2.log 2>&1
nice -n 5 python ofsi/rl2/evolve.py --final --workers 4 --final-per 16 --final-seed0 9000000 --out-name evolve2_final > evolve2_final.log 2>&1
echo FIN > evolve2.done
