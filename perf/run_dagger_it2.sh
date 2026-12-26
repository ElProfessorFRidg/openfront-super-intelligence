# DAgger iteration 2 : l'eleve = BC dagger2 e11 (beta 0.5), etiquettes professeur v5, schema 2 (src, x_*). Cartes de developpement uniquement (jamais GiantWorldMap/Australia/MiddleEast). seed 612.
export OFSI_OBS=v3 OFSI_FRACS=fine
python ofsi/rl2/collect_v2.py --maps World,Europe,NorthAmerica,Africa,Britannia,Oceania,Iceland,BlackSea,Caucasus,Canada --difficulties Medium --bots 20,50,100,200 --envs 4 --decisions 30000 --out data/dagger_v5_it2 --max-steps 1000 --overtime --shard 2000 --seed 612 --teacher v5 --student runs/bc_v5_dagger2/ckpt_e11.pt --beta 0.5
