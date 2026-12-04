#!/usr/bin/env bash
# Relance Neural Lab, plan AMENDE (rerun.PREREG_RERUN_AMENDEMENT_1). Usage : bash ofsi/rl2/neural_lab/run_rerun2.sh <voie> [pid_a_attendre]
# Chaque voie = UN processus lourd a la fois (2 voies au plus). Reprenable : un job dont la sortie existe est saute.
# Reinjection moteur (exploratoire en v1) : seulement pour le run principal e07/Europe et le controle de reproduction ; --no-reinject ailleurs (cout / 2).
# Sorties : reports/neural_lab/rerun/<nom>.json (+ _obs.npz), journaux <nom>.log. Suffixes : m1 = MASKSTOP=1 ; ns1 = NSTART_FIX=1 ; m0ns0 = ancien comportement.
set -u
cd "$(dirname "$0")/../../.."
M=/home/user/openfront-super-intelligence
export PATH=$PWD/tools/node24/node_modules/.bin:$PATH OFSI_OBS=v3 OFSI_FRACS=fine TSX_TSCONFIG_PATH=$M/vendor/openfront-engine/tsconfig.json
P=$PWD/.venv/bin/python; O=reports/neural_lab/rerun; mkdir -p $O
SC=ofsi/rl2/neural_lab/scenarios
E07=runs/_snap/spawn_e07.pt; E08=runs/_snap/spawn_it1_e08.pt; D3=runs/bc_v5_dagger3/ckpt_latest.pt

run() {  # outil nom maskstop nstart spawnfeat ckpt spec n_total [start] [n]
  local tool=$1 name=$2 ms=$3 ns=$4 sf=$5 ck=$6 spec=$7 nt=$8 st=${9:-0} n=${10:-0}
  if [ -f $O/$name.json ]; then echo "saute $name"; return; fi
  echo "debut $name $(date -u +%FT%TZ)"
  OFSI_MASKSTOP=$ms OFSI_NSTART_FIX=$ns OFSI_SPAWNFEAT=$sf nice -n 19 $P ofsi/rl2/neural_lab/$tool engine --ckpt $ck --spec $spec --out $O/$name.json --n-total $nt --start $st --n $n ${XA:-} > $O/$name.log 2>&1
  echo "fin $name $(date -u +%FT%TZ) code $?"
}
if [ -n "${2:-}" ]; then while kill -0 "$2" 2>/dev/null; do sleep 60; done; fi
case "$1" in
  A) XA=--no-reinject run pilot.py menace_e08_eu_m1ns1 1 1 share $E08 $SC/menace_reserve_v1.json 72
     run families.py naval_e08_eu_m1ns1 1 1 share $E08 $SC/invasion_navale_v1.json 72
     XA=--no-reinject run pilot.py menace_e08_na_m1ns1 1 1 share $E08 $SC/menace_reserve_na_v1.json 72
     run families.py cible_e07_eu_m1ns1 1 1 share $E07 $SC/cible_faible_v1.json 72
     run families.py naval_e07_eu_m1ns1 1 1 share $E07 $SC/invasion_navale_v1.json 72 ;;
  B) run pilot.py menace_e07_eu_m0ns0_lot1 0 0 share $E07 $SC/menace_reserve_v1.json 24 0 24
     run pilot.py menace_e07_eu_m1ns1 1 1 share $E07 $SC/menace_reserve_v1.json 72
     run families.py cible_e08_eu_m1ns1 1 1 share $E08 $SC/cible_faible_v1.json 72
     XA=--no-reinject run pilot.py menace_e07_na_m1ns1 1 1 share $E07 $SC/menace_reserve_na_v1.json 72
     XA=--no-reinject run pilot.py menace_d3_eu_m1ns1 1 1 legacy $D3 $SC/menace_reserve_v1.json 72 ;;
esac
