# Selection horizon 2500, 30 parties appariees, modele BC avec descripteur d'apparition corrige ($1 = ckpt, $2 = nom) ; apparition GLOUTONNE (decision du reseau), reste echantillonne.
export OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share
A="--maps Europe,NorthAmerica,Asia --bots 20,100 --games 5 --horizon 2500 --workers 4 --seed0 72000000"
python ofsi/rl2/eval_big.py --agent "spawngreedy:$1" $A --out benchmarks/sel_$2_n30.json
