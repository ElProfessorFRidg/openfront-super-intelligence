#!/usr/bin/env bash
# DEBIT de bout en bout (decisions/s, 1 processus moteur, professeur v5) : reference GELEE vs voie STR-060 vs toutes les voies rapides (OFSI_FAST=1 : + view, boat, ghost),
# voies ENTRELACEES par cas (meme etat thermique), puis passage a l'echelle (perf/scaling_probe.py, 1 et 4 processus).
# A lancer SEUL et sous verrou : flock -x /tmp/ofsi_timing.lock bash perf/bench_view.sh OUT
# Variables : H=300 GAMES=2 CASES=... H2=600 CASES2=... REF_REV=a6f2616 SCALE=1 (0 = sans passage a l'echelle)
set -uo pipefail
cd "$(dirname "$0")/.."
OUT=${1:?OUT}; mkdir -p "$OUT"
PY=${PY:-/home/user/openfront-super-intelligence/.venv/bin/python}
export OFSI_OBS=${OFSI_OBS:-v3} OFSI_FRACS=${OFSI_FRACS:-fine} PATH=$PWD/tools/node24/node_modules/.bin:$PATH
H=${H:-300}; GAMES=${GAMES:-2}; REF_REV=${REF_REV:-a6f2616}; SCALE=${SCALE:-1}
CASES=${CASES:-"Europe:20,Iceland:100:compact,Britannia:100,Africa:20:compact,World:100,GiantWorldMap:100"}
H2=${H2:-600}; CASES2=${CASES2:-"World:100,Europe:20,Britannia:100"}
STR060=border,inter,land,grid,build,spawn
uptime > "$OUT/uptime_avant.txt"; cat /proc/loadavg >> "$OUT/uptime_avant.txt"
run() { # lane horizon case tag
  case $1 in
    ref) "$PY" perf/bench_engine.py --lane ref --ref-rev "$REF_REV" --cases "$3" --horizon "$2" --games "$GAMES" ;;
    str060) "$PY" perf/bench_engine.py --lane fast --fast "$STR060" --cases "$3" --horizon "$2" --games "$GAMES" ;;
    all) "$PY" perf/bench_engine.py --lane fast --fast 1 --cases "$3" --horizon "$2" --games "$GAMES" ;;
  esac >> "$OUT/bench_$4_$1.jsonl" 2>>"$OUT/bench.err"
}
for C in ${CASES//,/ }; do for L in ref str060 all; do run $L "$H" "$C" h$H; done; done
[ -n "$CASES2" ] && for C in ${CASES2//,/ }; do for L in all str060 ref; do run $L "$H2" "$C" h$H2; done; done
if [ "$SCALE" = 1 ]; then
  OFSI_DAEMON="osi_ref_$REF_REV/daemon.mts" "$PY" perf/scaling_probe.py "1,4" 60 > "$OUT/scaling_ref.jsonl" 2>>"$OUT/bench.err"
  OFSI_FAST=1 "$PY" perf/scaling_probe.py "1,4" 60 > "$OUT/scaling_all.jsonl" 2>>"$OUT/bench.err"
  OFSI_FAST=$STR060 "$PY" perf/scaling_probe.py "1,4" 60 > "$OUT/scaling_str060.jsonl" 2>>"$OUT/bench.err"
fi
uptime > "$OUT/uptime_apres.txt"
echo "termine : $OUT"
