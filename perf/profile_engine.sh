#!/usr/bin/env bash
# Profil CPU Node (--cpu-prof) du demon moteur, voie de reference (branches OFSI_FAST=0 de l'adaptateur courant) puis voie rapide, UNE partie chacune.
# A LANCER QUAND LES COEURS SONT LIBRES. Usage : bash perf/profile_engine.sh [CAS] [HORIZON] [OUT_DIR]   (defaut : World:100 200)
# Ouvre les .cpuprofile dans Chrome DevTools (onglet Performance) ou speedscope ; resume texte par perf/cpuprof_summary.py.
set -euo pipefail
cd "$(dirname "$0")/.."
CASE=${1:-World:100}; HORIZON=${2:-200}; OUT=${3:-$PWD/perf/out/prof_$(date +%Y%m%d_%H%M%S)}
PY=${PY:-$PWD/.venv/bin/python}; [ -x "$PY" ] || PY=/home/user/openfront-super-intelligence/.venv/bin/python
export OFSI_OBS=${OFSI_OBS:-v3} OFSI_FRACS=${OFSI_FRACS:-fine}
for L in refflag fast; do
  "$PY" perf/bench_engine.py --lane $L --cases "$CASE" --horizon "$HORIZON" --games 1 --cpu-prof-dir "$OUT/$L" | tee "$OUT/$L.jsonl"
  for f in "$OUT/$L"/*.cpuprofile; do "$PY" perf/cpuprof_summary.py "$f" 30 > "${f%.cpuprofile}.txt"; echo "== $L : ${f%.cpuprofile}.txt"; head -40 "${f%.cpuprofile}.txt"; done
done
