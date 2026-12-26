#!/usr/bin/env bash
# Synthese finale de la relance (hors moteur, JSON seulement) : Holm GLOBAL sur tous les tests primaires pre-enregistres + critere GENERALISE.
# Usage : bash ofsi/rl2/neural_lab/run_synthese.sh   (ecrit reports/neural_lab/rerun_synthese_v2.json ; les runs absents sont ignores)
set -u
cd "$(dirname "$0")/../../.."
O=reports/neural_lab/rerun; MEN=(); FAM=()
for spec in "e07|Europe=menace_e07_eu_m1ns1" "e08|Europe=menace_e08_eu_m1ns1" "e07|NorthAmerica=menace_e07_na_m1ns1" "e08|NorthAmerica=menace_e08_na_m1ns1" "d3|Europe=menace_d3_eu_m1ns1"; do
  n=${spec#*=}; k=${spec%=*}; [ -f $O/${n}_analyse.json ] && MEN+=("menace|$k=$O/${n}_analyse.json")
done
# cible_faible v1 (0 paire valide : aucun test) n'entre pas ; v2 = cible2_* (amendement 3)
for spec in "e08|Europe=cible2_e08_eu_m1ns1" "e07|Europe=cible2_e07_eu_m1ns1" "e08|Europe=naval_e08_eu_m1ns1" "e07|Europe=naval_e07_eu_m1ns1"; do
  n=${spec#*=}; k=${spec%=*}; f=${n%%_*}; [ -f $O/${n}_analyse.json ] && FAM+=("$f|$k=$O/${n}_analyse.json")
done
.venv/bin/python ofsi/rl2/neural_lab/rerun.py synthese --menace "${MEN[@]}" --familles "${FAM[@]}" --q1 reports/neural_lab/rerun_compare_e07_europe.json --q1-stage corrige --out reports/neural_lab/rerun_synthese_v2.json
