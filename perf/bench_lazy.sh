#!/bin/bash
# Banc APPARIE de la voie `lazy` : memes parties (carte, bots, graine), ancienne selection de OFSI_FAST contre la nouvelle, ordre alterne. Une ligne JSON par partie.
#   bash perf/bench_lazy.sh <dossier adaptateur dans vendor/openfront-engine> <decisions> <fichier de sortie> CAS...
D=$1; H=$2; OUT=$3; shift 3; cd "$(dirname "$0")/.."; PY=${PY:-.venv/bin/python}
AV=border,inter,land,grid,build,spawn,view,boat,ghost; i=0; : > "$OUT"
for c in "$@"; do
  [ $((i % 2)) = 0 ] && L="avant apres" || L="apres avant"; i=$((i + 1))
  for v in $L; do
    [ $v = avant ] && F=$AV || F=$AV,lazy
    $PY perf/bench_engine.py --lane fast --fast-dir "$D" --fast "$F" --cases "$c" --horizon "$H" --games 1 --seed "lz$i" 2>/dev/null | grep '"decisions"' | grep -v summary | sed "s/^{/{\"voie\": \"$v\", /" >> "$OUT"
  done
done
