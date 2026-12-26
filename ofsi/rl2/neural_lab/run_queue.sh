#!/usr/bin/env bash
# File d'execution de la relance (remplace l'ordre de run_rerun2.sh / run_rerun3.sh ; memes commandes, memes noms de sorties) : chaque extension de l'amendement 2
# suit immediatement son lot 1. Usage : bash ofsi/rl2/neural_lab/run_queue.sh <voie A|B> [pid_a_attendre]. Deux voies au plus, un processus lourd par voie. Reprenable.
set -u
cd "$(dirname "$0")/../../.."
M=/home/user/openfront-super-intelligence
export PATH=$PWD/tools/node24/node_modules/.bin:$PATH OFSI_OBS=v3 OFSI_FRACS=fine TSX_TSCONFIG_PATH=$M/vendor/openfront-engine/tsconfig.json
P=$PWD/.venv/bin/python; O=reports/neural_lab/rerun; mkdir -p $O; SC=ofsi/rl2/neural_lab/scenarios
E07=runs/_snap/spawn_e07.pt; E08=runs/_snap/spawn_it1_e08.pt; D3=runs/bc_v5_dagger3/ckpt_latest.pt
run() {  # outil nom spawnfeat ckpt spec [extra...]   (72 graines, MASKSTOP=1, NSTART_FIX=1)
  local tool=$1 name=$2 sf=$3 ck=$4 spec=$5; shift 5
  if [ -f $O/$name.json ]; then echo "saute $name"; return; fi
  echo "debut $name $(date -u +%FT%TZ)"
  OFSI_MASKSTOP=1 OFSI_NSTART_FIX=1 OFSI_SPAWNFEAT=$sf nice -n 19 $P ofsi/rl2/neural_lab/$tool engine --ckpt $ck --spec $spec --out $O/$name.json --n-total 72 "$@" > $O/$name.log 2>&1
  echo "fin $name $(date -u +%FT%TZ) code $?"
}
ext() {  # outil nom ckpt spec [extra...]   (amendement 2 : lot 2, graines 072..215, si < 20 paires valides au lot 1)
  local tool=$1 name=$2 ck=$3 spec=$4; shift 4
  [ -f $O/$name.json ] || { echo "lot 1 absent : $name"; return; }
  if [ -f $O/${name}_lot2.json ]; then echo "saute ${name}_lot2"; return; fi
  $P ofsi/rl2/neural_lab/rerun.py rendement $O/$name.json > $O/${name}_rendement.txt; rc=$?
  if [ $rc -ne 3 ]; then echo "$name : $(cat $O/${name}_rendement.txt) paires valides >= 20, pas d'extension"; return; fi
  echo "debut ${name}_lot2 ($(cat $O/${name}_rendement.txt) paires valides au lot 1) $(date -u +%FT%TZ)"
  OFSI_MASKSTOP=1 OFSI_NSTART_FIX=1 OFSI_SPAWNFEAT=share nice -n 19 $P ofsi/rl2/neural_lab/$tool engine --ckpt $ck --spec $spec --out $O/${name}_lot2.json --n-total 216 --start 72 "$@" > $O/${name}_lot2.log 2>&1
  echo "fin ${name}_lot2 $(date -u +%FT%TZ) code $?"
}
ana() {  # analyse hors moteur d'un run menace (pilot.py analyse) : intercalee dans la voie pour respecter 2 processus lourds
  local name=$1 ck=$2 sf=${3:-share}; local raws="$O/$name.json"; [ -f $O/${name}_lot2.json ] && raws="$raws $O/${name}_lot2.json"
  [ -f $O/${name}_analyse.json ] && return; echo "analyse $name $(date -u +%FT%TZ)"
  OFSI_SPAWNFEAT=$sf nice -n 19 $P ofsi/rl2/neural_lab/pilot.py analyse --ckpt $ck --raw $raws --out $O/${name}_analyse.json > $O/${name}_analyse.log 2>&1
}
if [ -n "${2:-}" ]; then while kill -0 "$2" 2>/dev/null; do sleep 60; done; fi
case "$1" in
  A) ana menace_e07_eu_m1 $E07
     run pilot.py menace_e08_eu_m1ns1 share $E08 $SC/menace_reserve_v1.json --no-reinject
     ext pilot.py menace_e08_eu_m1ns1 $E08 $SC/menace_reserve_v1.json --no-reinject
     run families.py naval_e08_eu_m1ns1 share $E08 $SC/invasion_navale_v1.json
     ext families.py naval_e08_eu_m1ns1 $E08 $SC/invasion_navale_v1.json
     run pilot.py menace_e08_na_m1ns1 share $E08 $SC/menace_reserve_na_v1.json --no-reinject
     run families.py naval_e07_eu_m1ns1 share $E07 $SC/invasion_navale_v1.json ;;
  B) ext pilot.py menace_e07_eu_m1ns1 $E07 $SC/menace_reserve_v1.json
     ana menace_e07_eu_m1ns1 $E07; ana menace_e07_eu_m0ns0_lot1 $E07
     run families.py cible_e08_eu_m1ns1 share $E08 $SC/cible_faible_v1.json
     ext families.py cible_e08_eu_m1ns1 $E08 $SC/cible_faible_v1.json
     run pilot.py menace_e07_na_m1ns1 share $E07 $SC/menace_reserve_na_v1.json --no-reinject
     run pilot.py menace_d3_eu_m1ns1 legacy $D3 $SC/menace_reserve_v1.json --no-reinject
     run families.py cible_e07_eu_m1ns1 share $E07 $SC/cible_faible_v1.json ;;
esac
