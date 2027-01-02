# ECHANGE v5 -> dagger3 a K=1 : v5 ne decide QUE de l'apparition (premiere decision) ; dagger3 joue tout le reste. Isole le role du spawn dans l'ecart. Memes 30 parties de selection, horizon 2500.
export OFSI_OBS=v3 OFSI_FRACS=fine
A="--maps Europe,NorthAmerica,Asia --bots 20,100 --games 5 --horizon 2500 --workers 4 --seed0 72000000"
python ofsi/rl2/eval_big.py --agent "switch:1:teacher5|runs/bc_v5_dagger3/ckpt_latest.pt" $A --out benchmarks/switch1_v5_to_dagger3_n30.json
