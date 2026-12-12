#!/usr/bin/env bash
# Relance Neural Lab (PREREG_RERUN, rerun.py). Usage : bash ofsi/rl2/neural_lab/run_rerun.sh <voie> ; chaque voie = UN processus lourd a la fois (2 voies au plus).
# Reprenable : un job dont la sortie existe est saute. Sorties : reports/neural_lab/rerun/<nom>.json (+ _obs.npz), journaux <nom>.log.
set -u
cd "$(dirname "$0")/../../.."
M=/home/user/openfront-super-intelligence
export PATH=$PWD/tools/node24/node_modules/.bin:$PATH OFSI_OBS=v3 OFSI_FRACS=fine TSX_TSCONFIG_PATH=$M/vendor/openfront-engine/tsconfig.json
P=$PWD/.venv/bin/python; O=reports/neural_lab/rerun; mkdir -p $O
SC=ofsi/rl2/neural_lab/scenarios
E07=runs/_snap/spawn_e07.pt; E08=runs/_snap/spawn_it1_e08.pt; D3=runs/bc_v5_dagger3/ckpt_latest.pt

job() {  # nom maskstop spawnfeat ckpt spec n_total [start] [n]
  local name=$1 ms=$2 sf=$3 ck=$4 spec=$5 nt=$6 st=${7:-0} n=${8:-0}
  if [ -f $O/$name.json ]; then echo "saute $name"; return; fi
  echo "debut $name $(date -u +%FT%TZ)"
  OFSI_MASKSTOP=$ms OFSI_SPAWNFEAT=$sf nice -n 19 $P ofsi/rl2/neural_lab/pilot.py engine --ckpt $ck --spec $spec --out $O/$name.json --n-total $nt --start $st --n $n > $O/$name.log 2>&1
  echo "fin $name $(date -u +%FT%TZ) code $?"
}
fam() {  # nom maskstop spawnfeat ckpt spec n_total
  local name=$1 ms=$2 sf=$3 ck=$4 spec=$5 nt=$6
  if [ -f $O/$name.json ]; then echo "saute $name"; return; fi
  echo "debut $name $(date -u +%FT%TZ)"
  OFSI_MASKSTOP=$ms OFSI_SPAWNFEAT=$sf nice -n 19 $P ofsi/rl2/neural_lab/families.py engine --ckpt $ck --spec $spec --out $O/$name.json --n-total $nt > $O/$name.log 2>&1
  echo "fin $name $(date -u +%FT%TZ) code $?"
}
case "$1" in
  1) job menace_e07_eu_m1 1 share $E07 $SC/menace_reserve_v1.json 72
     job menace_e08_eu_m1 1 share $E08 $SC/menace_reserve_v1.json 72
     job menace_e07_na_m1 1 share $E07 $SC/menace_reserve_na_v1.json 72 ;;
  2) job menace_e07_eu_m0_lot1 0 share $E07 $SC/menace_reserve_v1.json 24 0 24
     job menace_e08_na_m1 1 share $E08 $SC/menace_reserve_na_v1.json 72
     job menace_d3_eu_m1 1 legacy $D3 $SC/menace_reserve_v1.json 72 ;;
  f1) fam cible_e08_eu_m1 1 share $E08 $SC/cible_faible_v1.json 72
      fam cible_e07_eu_m1 1 share $E07 $SC/cible_faible_v1.json 72 ;;
  f2) fam naval_e08_eu_m1 1 share $E08 $SC/invasion_navale_v1.json 72
      fam naval_e07_eu_m1 1 share $E07 $SC/invasion_navale_v1.json 72 ;;
esac
