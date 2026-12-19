#!/usr/bin/env bash
# Boucle automatique D1 (sans IA) : toutes les 10 min, fusionne les paquets finis du coordinateur dans les .partial.jsonl,
# puis, quand les 1 080 graines de chaque bras sont là, relance le pipeline local qui finalise (reprise) et calcule le verdict.
# Journal : compteurs seulement (aucune issue). Arrêt : touch /home/user/ofsi-worker/d1/STOP_AUTO
set -u
D=/home/user/ofsi-worker/d1; M=/home/user/openfront-super-intelligence; LOG=$D/auto.log
say() { echo "[$(date -u +%FT%TZ)] $*" >> "$LOG"; }
say "boucle auto D1 : demarrage (pid $$)"
while [ ! -f $D/STOP_AUTO ]; do
  [ -f $M/reports/d1/verdict.json ] && { say "verdict present : fin de la boucle"; break; }
  for arm in it4 it3; do
    out=$(cd $D && timeout 1800 python3 d1merge.py merge --arm $arm 2>&1 | tail -1)
    case "$out" in
      *REFUS*) say "REFUS fusion $arm : ${out:0:300}"; touch $D/REFUS_$arm;;
      \{*) say "fusion $arm : $out";;
      *) say "fusion $arm : erreur ${out:0:200}";;
    esac
  done
  c4=$(cd $D && python3 d1merge.py count | awk '$1=="it4"{print $2}'); c3=$(cd $D && python3 d1merge.py count | awk '$1=="it3"{print $2}')
  say "graines uniques : it4=$c4 it3=$c3"
  if [ "${c4:-0}" -ge 1080 ] && [ "${c3:-0}" -ge 1080 ] && ! pgrep -f run_pipeline_d1.sh >/dev/null; then
    say "1080/1080 sur les deux bras : relance du pipeline local (finalisation par reprise + verdict)"
    (cd $M && nohup bash perf/run_pipeline_d1.sh >> /tmp/d1_pipeline.log 2>&1 &)
  fi
  sleep 600
done
say "boucle auto D1 : arret"
