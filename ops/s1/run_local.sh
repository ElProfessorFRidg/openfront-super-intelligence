#!/bin/bash
# S1, bras OPEN et GUARD en local (reprise par eval_big apres un redemarrage). Relancer la meme commande suffit. Aucune issue lue : journal hors depot.
cd "$(dirname "$0")/../.." || exit 1
exec 9>/home/user/ofsi-worker/s1/local.lock; flock -n 9 || { echo "deja en cours"; exit 0; }
unset OFSI_COORD_TOKEN OPEN_SI_ADMIN_TOKEN; export OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share; mkdir -p reports/s1/bruts; CK=runs/_snap/spawn_it5_last.pt
for p in $(seq 0 17); do   # paquets de 15 graines, OPEN puis GUARD : avancement equilibre
  b=20; [ $p -ge 9 ] && b=100
  for arm in OPEN GUARD; do
    [ $arm = OPEN ] && A="open5:300:$CK" || A="guard5:0.3:1.5:10:$CK"; o=reports/s1/bruts/s1_${arm}_p$(printf %02d $p).json; [ -s "$o" ] && continue
    .venv/bin/python -u ofsi/rl2/eval_big.py --agent "$A" --maps NorthAmerica --bots $b --games 15 --horizon 2500 --seed0 $((85000000 + p * 15)) --workers 4 --out "$o" >> /home/user/ofsi-worker/s1/local.log 2>&1 || echo "$(date -u) echec $arm $p" >> /home/user/ofsi-worker/s1/local.err
  done
done
date -u +"%F %T S1 local termine" >> /home/user/ofsi-worker/s1/local.done
