# ECHANGE D'AGENT A ETAT EGAL (STR-039/041) : memes 30 parties de selection (72 000 001+), horizon 2500, decision d'echange K=300 (~6 000 ticks, milieu de partie). Le debut de partie est identique a l'agent pur (graines et RNG isoles) : seule la suite change.
# (1) dagger3 -> v5 : v5 peut-il rattraper une partie engagee par dagger3 ? (2) v5 -> dagger3 : dagger3 peut-il conserver un avantage de v5 ? Comparaison a long_dagger3_n30 / long_v5_n30.
export OFSI_OBS=v3 OFSI_FRACS=fine
A="--maps Europe,NorthAmerica,Asia --bots 20,100 --games 5 --horizon 2500 --workers 4 --seed0 72000000"
D=runs/bc_v5_dagger3/ckpt_latest.pt
python ofsi/rl2/eval_big.py --agent "switch:300:$D|teacher5" $A --out benchmarks/switch300_dagger3_to_v5_n30.json
python ofsi/rl2/eval_big.py --agent "switch:300:teacher5|$D" $A --out benchmarks/switch300_v5_to_dagger3_n30.json
