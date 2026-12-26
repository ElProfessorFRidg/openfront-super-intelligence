# Evaluation du modele neuronal imitant v5 (grille de fractions fine) sur les 66 parties de confirmation (graines 62 000 001+), memes que confirm_v2_n66 / confirm_v5_n66
export OFSI_OBS=v3 OFSI_FRACS=fine
python ofsi/rl2/eval_big.py --agent "$1" --maps Europe,NorthAmerica,Asia --bots 20,100 --games 11 --horizon 1000 --workers 3 --seed0 62000000 --out "$2"
