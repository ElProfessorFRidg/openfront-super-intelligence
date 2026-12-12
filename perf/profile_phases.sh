#!/usr/bin/env bash
# Profils CPU (node --cpu-prof) du demon sur parties LONGUES, une partie par cas et par voie, resumes par phase et par fenetre (debut/milieu/fin).
# A lancer sous verrou : flock -x /tmp/ofsi_timing.lock bash perf/profile_phases.sh OUT [H] [CASES] [LANES]
#   LANES : liste de "nom=valeur_OFSI_FAST" (defaut : ref=0 str060=border,inter,land,grid,build,spawn all=1)
set -uo pipefail
cd "$(dirname "$0")/.."
OUT=${1:?OUT}; H=${2:-500}; CASES=${3:-"World:100,Europe:20,Britannia:100"}; LANES=${4:-"ref=0 str060=border,inter,land,grid,build,spawn all=1"}
PY=${PY:-/home/user/openfront-super-intelligence/.venv/bin/python}
export OFSI_OBS=${OFSI_OBS:-v3} OFSI_FRACS=${OFSI_FRACS:-fine} PATH=$PWD/tools/node24/node_modules/.bin:$PATH
mkdir -p "$OUT"; uptime > "$OUT/uptime_avant.txt"
for C in ${CASES//,/ }; do for LV in $LANES; do L=${LV%%=*}; V=${LV#*=}; D="$OUT/${C//:/_}_$L"
  "$PY" perf/bench_engine.py --lane fast --fast "$V" --cases "$C" --horizon "$H" --games 1 --cpu-prof-dir "$D" > "$D.jsonl" 2>"$D.err"
  for f in "$D"/*.cpuprofile; do "$PY" perf/cpuprof_phases.py "$f" 3 15 > "$D.phases.txt"; done
done; done
uptime > "$OUT/uptime_apres.txt"
