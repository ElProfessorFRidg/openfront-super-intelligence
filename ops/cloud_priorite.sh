#!/bin/bash
# Cloud : la collecte ne doit pas freiner l'entrainement. `nice` seul est sans effet entre sessions (sched_autogroup) : il faut baisser l'autogroupe. Relance sans danger ; boucle toutes les 60 s.
while true; do
  for q in $(pgrep -f "distributed.worker.worker|ofsi-worker/repo.*(collect_v2|daemon.mts)"); do
    grep -q "nice 19" /proc/$q/autogroup 2>/dev/null || echo 19 > /proc/$q/autogroup 2>/dev/null
    chrt -a -i -p 0 $q 2>/dev/null
  done; sleep 60
done
