#!/bin/bash
# Auto-jeu : entrainement, duels, controle, evaluation contre bots. Protocole : docs/JOURNAL.md 2026-11-29 (auto-jeu). Reprenable.
cd "$(dirname "$0")"; . .venv/bin/activate; export PATH=$PWD/tools/node24/node_modules/.bin:$PATH
C=runs/arm_C_medium/ckpt_latest.pt
[ -f runs/sp_a/ckpt_latest.pt ] && grep -q "budget atteint" sp_a.log 2>/dev/null || nice -n 5 python ofsi/rl2/ppo2.py --name sp_a --init $C --selfplay-opp $C --envs 6 --T 64 --max-decisions 120000 --seed 400 --ckpt-every 5 --lr 3e-5 --ent 0.005 --value-warmup 8 --kl-ref 0.1 --bc-coef 0.1 --stage0 2 $( [ -f runs/sp_a/ckpt_latest.pt ] && echo --resume ) >> sp_a.log 2>&1
nice -n 5 python ofsi/rl2/duel.py runs/sp_a/ckpt_latest.pt $C --per 4 --workers 3 --out benchmarks/sp_duel_cand_vs_champ.json > sp_duel1.log 2>&1
nice -n 5 python ofsi/rl2/duel.py $C $C --per 2 --workers 3 --seed0 12000000 --out benchmarks/sp_duel_control.json > sp_duel2.log 2>&1
for pair in "champ:$C" "cand:runs/sp_a/ckpt_latest.pt"; do n=${pair%%:*}; c=${pair#*:}
  nice -n 5 python ofsi/rl2/eval2.py --agent $c --per 8 --difficulties Medium --seed0 10000000 --envs 6 --sample --out benchmarks/sp_bots_$n.json > sp_bots_$n.log 2>&1; done
echo FIN > sp.done
