#!/bin/bash
# Boucle sans IA : toutes les 10 min, keepbusy.py. Arrêt : touch /home/user/ofsi-worker/keepbusy/STOP_KEEPBUSY
D=/home/user/ofsi-worker/keepbusy; mkdir -p $D
while [ ! -f $D/STOP_KEEPBUSY ]; do
  /home/user/openfront-super-intelligence/.venv/bin/python /home/user/openfront-super-intelligence/ops/keepbusy/keepbusy.py >> $D/keepbusy.log 2>&1
  sleep 600
done
echo "$(date -u +%FT%TZ) arrêt demandé" >> $D/keepbusy.log
