# ECHANGE v5 -> dagger3 a K=100 puis K=30 (STR-039/041) : localiser OU se joue l'ecart (ouverture). Memes 30 parties de selection, horizon 2500. A comparer a long_dagger3 (5/30), switch300 (15/30), long_v5 (19/30).
export OFSI_OBS=v3 OFSI_FRACS=fine
A="--maps Europe,NorthAmerica,Asia --bots 20,100 --games 5 --horizon 2500 --workers 4 --seed0 72000000"
D=runs/bc_v5_dagger3/ckpt_latest.pt
python ofsi/rl2/eval_big.py --agent "switch:100:teacher5|$D" $A --out benchmarks/switch100_v5_to_dagger3_n30.json
python ofsi/rl2/eval_big.py --agent "switch:30:teacher5|$D" $A --out benchmarks/switch30_v5_to_dagger3_n30.json
