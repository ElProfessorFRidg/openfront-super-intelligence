#!/usr/bin/env bash
# Enveloppe de perf/profile_phases.sh a lancer sous « flock -x /tmp/ofsi_timing.lock » ; suspend les tests d'identite de PAUSE_DIR pendant le profil.
cd "$(dirname "$0")/.."
OUT=${1:?OUT}; PAUSE_DIR=${2:-}; shift 2
mkdir -p "$OUT"
[ -n "$PAUSE_DIR" ] && bash perf/pause_identity.sh STOP "$PAUSE_DIR" > "$OUT/paused.txt"
pgrep -af 'daemon.mts|bench_engine|scaling_probe|diff_engine' > "$OUT/processes_at_start.txt"
bash perf/profile_phases.sh "$OUT" "$@"
[ -n "$PAUSE_DIR" ] && bash perf/pause_identity.sh CONT "$PAUSE_DIR" >> "$OUT/paused.txt"
