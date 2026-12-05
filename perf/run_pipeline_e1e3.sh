#!/bin/bash
# EVALUATION E1/E3 (pre-enregistree : docs/PREREGISTRATION_E1E3.md ; STR-088 §A). NE PAS lancer automatiquement : a lancer a la main APRES la fin d'H6
# (ou avec E1E3_ALLOW_CONCURRENT=1 et WORKERS<=2). Reprenable : chaque bras/bloc reprend via eval_resume (manifeste d'identite) ; un JSON final existant est saute.
# Ordre : NA1 (A0, A2, A1 puis B0..B3) -> regle de futilite E1 (non contraignante) -> NA2 -> CTRL -> verdict unique.
# AUCUNE recopie de vendor/openfront-engine/osi ici : la copie de l'adaptateur doit deja etre identique a adapter/ (verifie ci-dessous ; sinon arret).
set -euo pipefail; cd "$(dirname "$0")/.."; . .venv/bin/activate
export PATH=$PWD/tools/node24/node_modules/.bin:$PATH OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share PYTHONPATH=.
WORKERS=${WORKERS:-4}; M=reports/e1e3/pipeline; mkdir -p $M
CK=runs/_snap/spawn_it3_last.pt; FD=reports/e1e3/forced

# ---- garde-fous (aucune modification) ----
if ! diff -rq adapter vendor/openfront-engine/osi >/dev/null; then echo "ARRET : vendor/openfront-engine/osi differe de adapter/ (ne pas recopier pendant une autre evaluation ; voir docs/E1E3_PREPARATION.md)"; exit 5; fi
if pgrep -f "ofsi/rl2/eval_big.py" >/dev/null; then
  if [ "${E1E3_ALLOW_CONCURRENT:-0}" != "1" ] || [ "$WORKERS" -gt 2 ]; then echo "ARRET : une autre evaluation (eval_big) tourne ; attendre sa fin, ou E1E3_ALLOW_CONCURRENT=1 WORKERS<=2"; exit 6; fi
fi
if [ -n "$(git status --porcelain --untracked-files=no -- ofsi adapter)" ]; then echo "ARRET : ofsi/ ou adapter/ modifies non commites (git_dirty -> REFUS du verdict)"; exit 8; fi
[ "$(sha256sum $CK | cut -d' ' -f1)" = "c36498f11fa20e06bbdd732fe3489c8bf2b5a39002b49c105221864ea1bbf9c6" ] || { echo "ARRET : SHA du checkpoint it3 inattendu"; exit 9; }
for f in $FD/v5_natif.json $FD/it3_argmax_natif.json; do [ -f $f ] || { echo "ARRET : $f absent (plan hors ligne pre-enregistre)"; exit 10; }; done
python ofsi/rl2/test_spawn_decode.py >/dev/null || { echo "ARRET : tests E1/E3 en echec"; exit 11; }
echo "plan E1/E3 sha256 = $(python ofsi/rl2/e1e3_verdict.py --stage final --plan-sha)" | tee -a $M/journal.txt

declare -A AG=( [A0]="spawndec:argmax:spawngreedy:$CK" [A1]="spawndec:tie_uniform:spawngreedy:$CK" [A2]="spawndec:sample:spawngreedy:$CK" [A3]="spawndec:geo_generic:spawngreedy:$CK"
                [B0]="spawndec:native:teacher5" [B1]="spawndec:tie_uniform:teacher5" [B2]="spawndec:forced:$FD/it3_argmax_natif.json:teacher5" [B3]="spawndec:forced:$FD/v5_natif.json:spawngreedy:$CK" )
declare -A BL=( [NA1]="--maps NorthAmerica --bots 20,100 --games 75 --seed0 91000000" [NA2]="--maps NorthAmerica --bots 20,100 --games 75 --seed0 91000150"
                [CTRL]="--maps Europe,Asia --bots 20,100 --games 45 --seed0 91001000" )
run() {   # run BRAS BLOC
  local out=benchmarks/e1e3_$1_$2.json
  if [ -f $out ] && python -c "import json,sys; d=json.load(open('$out')); sys.exit(1 if any('error' in p for p in d['parties']) else 0)"; then echo "deja fait : $out"; return; fi   # parties en erreur -> rejouees (eval_resume)
  echo "$(date -u +%FT%TZ) debut $1 $2" >> $M/journal.txt
  nice -n 10 python ofsi/rl2/eval_e1e3.py --agent "${AG[$1]}" ${BL[$2]} --horizon 2500 --workers $WORKERS --out $out
  echo "$(date -u +%FT%TZ) fin $1 $2" >> $M/journal.txt
}

# ---- etape 1 : NA1 ----
for a in A0 A2 A1; do run $a NA1; done
if [ ! -f $M/futilite.json ]; then python ofsi/rl2/e1e3_verdict.py --stage futilite --out $M/futilite.json > /dev/null || { echo "ARRET : REFUS a l'etape de futilite"; exit 7; }; fi
STOP=$(python -c "import json;print(int(json.load(open('$M/futilite.json'))['arret_futilite']))")
[ "$STOP" = "1" ] && touch $M/e1_arrete && echo "E1 ARRETE (futilite, non contraignant) : A2 non joue sur NA2/CTRL" | tee -a $M/journal.txt
for a in B0 B1 B2 B3; do run $a NA1; done
# ---- etape 2 : NA2 ----
for a in A0 A1 B0 B1 B2 B3; do run $a NA2; done
[ -f $M/e1_arrete ] || run A2 NA2
# ---- etape 3 : controles Europe/Asia ----
for a in A0 A1 B0 B1; do run $a CTRL; done
[ -f $M/e1_arrete ] || run A2 CTRL
# ---- facultatif (exploratoire) ----
if [ "${E1E3_WITH_A3:-0}" = "1" ]; then run A3 NA1; run A3 NA2; fi
# ---- analyse unique ----
ARGS=""; [ -f $M/e1_arrete ] && ARGS="$ARGS --e1-arrete"; [ "${E1E3_WITH_A3:-0}" = "1" ] && ARGS="$ARGS --avec-A3"
python ofsi/rl2/e1e3_verdict.py --stage final $ARGS --out reports/e1e3/verdict_e1e3.json > /dev/null && echo "verdict : reports/e1e3/verdict_e1e3.json" | tee -a $M/journal.txt
touch $M/all.done
