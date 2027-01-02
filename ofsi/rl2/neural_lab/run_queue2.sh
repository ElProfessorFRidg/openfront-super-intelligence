#!/usr/bin/env bash
# Suite de run_queue.sh (memes fonctions, memes noms de sorties, memes commandes moteur) avec les analyses hors moteur INTERCALEES dans les deux voies,
# pour ne jamais depasser 2 processus lourds. Reprenable (sortie existante sautee). Extensions (lot 2) uniquement pour les runs listes par l'amendement 2.
# Usage : bash ofsi/rl2/neural_lab/run_queue2.sh <A|B> [pid_a_attendre]
set -u
cd "$(dirname "$0")/../../.."
M=/home/user/openfront-super-intelligence
export PATH=$PWD/tools/node24/node_modules/.bin:$PATH OFSI_OBS=v3 OFSI_FRACS=fine OFSI_MASKSTOP=1 TSX_TSCONFIG_PATH=$M/vendor/openfront-engine/tsconfig.json
P=$PWD/.venv/bin/python; O=reports/neural_lab/rerun; mkdir -p $O; SC=ofsi/rl2/neural_lab/scenarios; V=$M/data/val_common_v3
E07=runs/_snap/spawn_e07.pt; E08=runs/_snap/spawn_it1_e08.pt; D3=runs/bc_v5_dagger3/ckpt_latest.pt
run() {  # outil nom spawnfeat ckpt spec [extra...]   (72 graines, MASKSTOP=1, NSTART_FIX=1)
  local tool=$1 name=$2 sf=$3 ck=$4 spec=$5; shift 5
  if [ -f $O/$name.json ]; then echo "saute $name"; return; fi
  echo "debut $name $(date -u +%FT%TZ)"
  OFSI_NSTART_FIX=1 OFSI_SPAWNFEAT=$sf nice -n 19 $P ofsi/rl2/neural_lab/$tool engine --ckpt $ck --spec $spec --out $O/$name.json --n-total 72 "$@" > $O/$name.log 2>&1
  echo "fin $name $(date -u +%FT%TZ) code $?"
}
ext() {  # outil nom ckpt spec [extra...]   (amendement 2 : lot 2, graines 072..215, si < 20 paires valides au lot 1)
  local tool=$1 name=$2 ck=$3 spec=$4; shift 4
  [ -f $O/$name.json ] || { echo "lot 1 absent : $name"; return; }
  if [ -f $O/${name}_lot2.json ]; then echo "saute ${name}_lot2"; return; fi
  $P ofsi/rl2/neural_lab/rerun.py rendement $O/$name.json > $O/${name}_rendement.txt; rc=$?
  if [ $rc -ne 3 ]; then echo "$name : $(cat $O/${name}_rendement.txt) paires valides >= 20, pas d'extension"; return; fi
  echo "debut ${name}_lot2 ($(cat $O/${name}_rendement.txt) paires valides au lot 1) $(date -u +%FT%TZ)"
  OFSI_NSTART_FIX=1 OFSI_SPAWNFEAT=share nice -n 19 $P ofsi/rl2/neural_lab/$tool engine --ckpt $ck --spec $spec --out $O/${name}_lot2.json --n-total 216 --start 72 "$@" > $O/${name}_lot2.log 2>&1
  echo "fin ${name}_lot2 $(date -u +%FT%TZ) code $?"
}
ana() {  # outil(pilot.py|families.py) nom ckpt [spawnfeat] : analyse hors moteur, lot 1 + lot 2 fusionnes
  local tool=$1 name=$2 ck=$3 sf=${4:-share}; local raws="$O/$name.json"; [ -f $O/${name}_lot2.json ] && raws="$raws $O/${name}_lot2.json"
  [ -f $O/$name.json ] || { echo "absent : $name"; return; }
  [ -f $O/${name}_analyse.json ] && return; echo "analyse $name $(date -u +%FT%TZ)"
  OFSI_SPAWNFEAT=$sf nice -n 19 $P ofsi/rl2/neural_lab/$tool analyse --ckpt $ck --raw $raws --out $O/${name}_analyse.json > $O/${name}_analyse.log 2>&1
  echo "fin analyse $name $(date -u +%FT%TZ) code $?"
}
sondes() {  # tag ckpt spawnfeat : rerun.py probes (val_common_v3 + etats Forge hors distribution de ce checkpoint)
  local c=$1 ck=$2 sf=$3 F=""; [ -f $O/sondes_$c.json ] && return
  for r in $O/menace_${c}_eu_m1ns1.json $O/menace_${c}_eu_m1ns1_lot2.json $O/menace_${c}_na_m1ns1.json $O/cible2_${c}_eu_m1ns1.json $O/cible2_${c}_eu_m1ns1_lot2.json $O/naval_${c}_eu_m1ns1.json $O/naval_${c}_eu_m1ns1_lot2.json; do [ -f $r ] && F="$F $r"; done
  echo "sondes $c ($F) $(date -u +%FT%TZ)"
  OFSI_SPAWNFEAT=$sf nice -n 19 $P ofsi/rl2/neural_lab/rerun.py probes --ckpt $ck --val $V --forge $F --out $O/sondes_$c.json > $O/sondes_$c.log 2>&1
  echo "fin sondes $c $(date -u +%FT%TZ) code $?"
}
lens() {  # tag ckpt spawnfeat : pilot.py lens (Action Jacobian Lens) sur val_common_v3
  local c=$1 ck=$2 sf=$3; [ -f $O/lens_$c.json ] && return; echo "lens $c $(date -u +%FT%TZ)"
  OFSI_SPAWNFEAT=$sf nice -n 19 $P ofsi/rl2/neural_lab/pilot.py lens --ckpt $ck --val $V --out $O/lens_$c.json > $O/lens_$c.log 2>&1
  echo "fin lens $c $(date -u +%FT%TZ) code $?"
}
if [ -n "${2:-}" ]; then while kill -0 "$2" 2>/dev/null; do sleep 60; done; fi
case "$1" in
  # cible_faible_v1 (manipulation par le neutre) : 0 paire valide sur e08 -> amendement 3, cible_faible_v2 (tiers) sous le nom cible2_* ; v1 n'est plus lance.
  A) ana pilot.py menace_e08_na_m1ns1 $E08
     ana families.py naval_e08_eu_m1ns1 $E08
     run families.py cible2_e08_eu_m1ns1 share $E08 $SC/cible_faible_v2.json
     ext families.py cible2_e08_eu_m1ns1 $E08 $SC/cible_faible_v2.json
     ana families.py cible2_e08_eu_m1ns1 $E08
     lens e08 $E08 share; lens d3 $D3 legacy
     sondes e08 $E08 share
     touch $O/.voieA_finie ;;
  B) run pilot.py menace_e07_na_m1ns1 share $E07 $SC/menace_reserve_na_v1.json --no-reinject
     ana pilot.py menace_e07_na_m1ns1 $E07
     run pilot.py menace_d3_eu_m1ns1 legacy $D3 $SC/menace_reserve_v1.json --no-reinject
     ana pilot.py menace_d3_eu_m1ns1 $D3 legacy
     sondes d3 $D3 legacy
     run families.py naval_e07_eu_m1ns1 share $E07 $SC/invasion_navale_v1.json
     ana families.py naval_e07_eu_m1ns1 $E07
     run families.py cible2_e07_eu_m1ns1 share $E07 $SC/cible_faible_v2.json
     ana families.py cible2_e07_eu_m1ns1 $E07
     sondes e07 $E07 share
     touch $O/.voieB_finie ;;
esac
