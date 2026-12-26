#!/usr/bin/env bash
# Analyses hors moteur de la relance (apres run_rerun2.sh). Usage : bash ofsi/rl2/neural_lab/run_rerun_analyse.sh <etape>
#   menace  : pilot.py analyse de chaque run menace present ; familles : families.py analyse ; compare : ancien vs corrige ; sondes : rerun.py probes ; lens : pilot.py lens (e08, d3)
# Un seul processus a la fois (sequentiel). Reprenable : sortie existante sautee.
set -u
cd "$(dirname "$0")/../../.."
M=/home/user/openfront-super-intelligence
export OFSI_OBS=v3 OFSI_FRACS=fine OFSI_MASKSTOP=1
P="nice -n 19 $PWD/.venv/bin/python"; O=reports/neural_lab/rerun; V=$M/data/val_common_v3
E07=runs/_snap/spawn_e07.pt; E08=runs/_snap/spawn_it1_e08.pt; D3=runs/bc_v5_dagger3/ckpt_latest.pt
ck() { case $1 in *_e07_*) echo $E07 ;; *_e08_*) echo $E08 ;; *_d3_*) echo $D3 ;; esac; }
sf() { case $1 in *_d3_*) echo legacy ;; *) echo share ;; esac; }
case "$1" in
  menace) for r in $O/menace_*.json; do b=$(basename $r .json); case $b in *_analyse|*_lot2) continue ;; esac
            [ -f $O/${b}_analyse.json ] && continue; R=$r; [ -f $O/${b}_lot2.json ] && R="$r $O/${b}_lot2.json"
            echo "analyse $b"; OFSI_SPAWNFEAT=$(sf $b) $P ofsi/rl2/neural_lab/pilot.py analyse --ckpt $(ck $b) --raw $R --out $O/${b}_analyse.json; done ;;
  familles) for r in $O/cible_*.json $O/naval_*.json; do [ -f "$r" ] || continue; b=$(basename $r .json); case $b in *_analyse|*_lot2) continue ;; esac
            [ -f $O/${b}_analyse.json ] && continue; R=$r; [ -f $O/${b}_lot2.json ] && R="$r $O/${b}_lot2.json"
            echo "analyse $b"; OFSI_SPAWNFEAT=$(sf $b) $P ofsi/rl2/neural_lab/families.py analyse --ckpt $(ck $b) --raw $R --out $O/${b}_analyse.json; done ;;
  sondes) for c in e07 e08 d3; do [ -f $O/sondes_$c.json ] && continue; F=""
            for r in $O/menace_${c}_eu_m1ns1.json $O/menace_${c}_eu_m1ns1_lot2.json $O/menace_${c}_na_m1ns1.json $O/cible_${c}_eu_m1ns1.json $O/cible_${c}_eu_m1ns1_lot2.json $O/naval_${c}_eu_m1ns1.json $O/naval_${c}_eu_m1ns1_lot2.json; do [ -f $r ] && F="$F $r"; done
            ckp=$(ck _${c}_); OFSI_SPAWNFEAT=$(sf _${c}_) $P ofsi/rl2/neural_lab/rerun.py probes --ckpt $ckp --val $V --forge $F --out $O/sondes_$c.json; done ;;
  lens) for c in e08 d3; do [ -f $O/lens_$c.json ] && continue; ckp=$(ck _${c}_); OFSI_SPAWNFEAT=$(sf _${c}_) $P ofsi/rl2/neural_lab/pilot.py lens --ckpt $ckp --val $V --out $O/lens_$c.json; done ;;
esac
