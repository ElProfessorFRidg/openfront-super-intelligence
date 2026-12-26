# HYBRIDE (pas un agent autonome) : le reseau BC-spawn (descripteur corrige, apparition gloutonne) ne decide QUE l'apparition (K=1) ; DAgger3 (legacy, gele) joue le reste. Isole la contribution d'un spawn NEURONAL corrige (STR-049/051).
export OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share
A="--maps Europe,NorthAmerica,Asia --bots 20,100 --games 5 --horizon 2500 --workers 3 --seed0 72000000"
python ofsi/rl2/eval_big.py --agent "switch:1:spawngreedy:runs/_snap/spawn_e04.pt|runs/bc_v5_dagger3/ckpt_latest.pt" $A --out benchmarks/switch1_spawnE04_to_dagger3_n30.json
