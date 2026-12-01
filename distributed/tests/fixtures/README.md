`trace_real_sample.json` : trace REELLE (3 parties, 150 decisions chacune) produite par le vrai moteur OpenFront au commit epingle :
`python ofsi/rl2/eval2.py --agent teacher --per 1 --difficulties Easy,Medium --maps heldout --bots 12 --envs 4 --max-steps 150 --seed0 3000000 --trace 3 --trace-out trace_agent.json --out eval_agent.json`
Sert aux tests de la page « Parties » et du format des traces ; ne pas l'editer a la main.
