#!/usr/bin/env bash
# Extensions de l'amendement 2 (rerun.PREREG_RERUN_AMENDEMENT_2) : un run corrige avec < 20 paires valides a 72 graines est etendu aux graines 072..215 (lot2).
# Usage : bash ofsi/rl2/neural_lab/run_rerun3.sh <voie C|D> [pid_a_attendre]. Un processus lourd a la fois par voie. Reprenable.
set -u
cd "$(dirname "$0")/../../.."
M=/home/user/openfront-super-intelligence
export PATH=$PWD/tools/node24/node_modules/.bin:$PATH OFSI_OBS=v3 OFSI_FRACS=fine TSX_TSCONFIG_PATH=$M/vendor/openfront-engine/tsconfig.json
P=$PWD/.venv/bin/python; O=reports/neural_lab/rerun; SC=ofsi/rl2/neural_lab/scenarios
E07=runs/_snap/spawn_e07.pt; E08=runs/_snap/spawn_it1_e08.pt
ext() {  # outil nom ckpt spec [extra]
  local tool=$1 name=$2 ck=$3 spec=$4 xa=${5:-}
  while [ ! -f $O/$name.json ]; do sleep 120; done                       # attend le lot 1 (produit par run_rerun2.sh)
  if [ -f $O/${name}_lot2.json ]; then echo "saute ${name}_lot2"; return; fi
  $P ofsi/rl2/neural_lab/rerun.py rendement $O/$name.json > $O/${name}_rendement.txt; rc=$?
  if [ $rc -ne 3 ]; then echo "$name : $(cat $O/${name}_rendement.txt) paires valides >= 20, pas d'extension"; return; fi
  echo "debut ${name}_lot2 ($(cat $O/${name}_rendement.txt) paires valides au lot 1) $(date -u +%FT%TZ)"
  OFSI_MASKSTOP=1 OFSI_NSTART_FIX=1 OFSI_SPAWNFEAT=share nice -n 19 $P ofsi/rl2/neural_lab/$tool engine --ckpt $ck --spec $spec --out $O/${name}_lot2.json --n-total 216 --start 72 $xa > $O/${name}_lot2.log 2>&1
  echo "fin ${name}_lot2 $(date -u +%FT%TZ) code $?"
}
if [ -n "${2:-}" ]; then while kill -0 "$2" 2>/dev/null; do sleep 60; done; fi
case "$1" in
  C) ext pilot.py menace_e07_eu_m1ns1 $E07 $SC/menace_reserve_v1.json
     ext families.py cible_e08_eu_m1ns1 $E08 $SC/cible_faible_v1.json ;;
  D) ext pilot.py menace_e08_eu_m1ns1 $E08 $SC/menace_reserve_v1.json --no-reinject
     ext families.py naval_e08_eu_m1ns1 $E08 $SC/invasion_navale_v1.json ;;
esac
