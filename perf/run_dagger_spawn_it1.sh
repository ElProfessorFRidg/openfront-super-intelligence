# DAgger it1 de l'eleve SPAWN-AWARE (bc_v5_spawn e07, OFSI_SPAWNFEAT=share), etiquettes professeur v5, voie rapide par defaut. Cartes de developpement uniquement. seed 712.
export OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share
python ofsi/rl2/collect_v2.py --maps World,Europe,NorthAmerica,Africa,Britannia,Oceania,Iceland,BlackSea,Caucasus,Canada --difficulties Medium --bots 20,50,100,200 --envs 4 --decisions 30000 --out data/dagger_spawn_it1 --max-steps 1000 --overtime --shard 2000 --seed 712 --teacher v5 --student runs/_snap/spawn_e07.pt --beta 0.5
