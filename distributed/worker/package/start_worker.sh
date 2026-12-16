#!/usr/bin/env bash
# Worker OpenFront SI (Linux). Prerequis : un checkout du projet ou `./ofsi.sh setup` a ete execute (moteur + .venv), designe par runtime_root.
# Premier lancement : configuration interactive. Redemarrage automatique apres une erreur. Pause : touch worker-data/PAUSE ; arret : touch worker-data/STOP
set -u; cd "$(dirname "$0")"
PY="${OFSI_WORKER_PYTHON:-python3}"
[ -f worker.json ] || "$PY" -B -m distributed.worker.worker --config worker.json --init || exit 1
while true; do
  "$PY" -B -m distributed.worker.worker --config worker.json; rc=$?
  [ $rc -eq 2 ] && { echo "arret definitif (voir ci-dessus)"; exit 2; }
  [ -f worker-data/STOPPED ] && { rm -f worker-data/STOPPED; exit 0; }
  echo "worker arrete (code $rc), redemarrage dans 30 s"; sleep 30
done
