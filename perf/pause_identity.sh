#!/usr/bin/env bash
# Suspend (STOP) ou reprend (CONT) les tests d'identite non chronometres lances depuis un repertoire donne (pour ne pas perturber une mesure de temps).
# Usage : bash perf/pause_identity.sh STOP|CONT REPERTOIRE
SIG=${1:?STOP|CONT}; DIR=${2:?REPERTOIRE}
for p in $(pgrep -f "diff_engine.py|daemon.mts|run_view_identity"); do
  c=$(readlink /proc/$p/cwd 2>/dev/null) || continue
  case "$c" in "$DIR"*) kill -"$SIG" "$p" 2>/dev/null && echo "$SIG $p $c";; esac
done
