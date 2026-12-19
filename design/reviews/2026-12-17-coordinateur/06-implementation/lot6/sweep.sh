#!/bin/bash
# Balayage statique des textes affichés dans web/js : comptes par motif (hors lignes de commentaire pures)
cd /home/user/openfront-super-intelligence/distributed/coordinator/web/js
strip() { grep -rn "$1" "${@:2}" . | grep -vE "^\S+:[0-9]+:\s*(//|/\*|\*)"; }
c1=$(strip '[a-zé]\(s\)' -E | wc -l); c2=$(grep -rn "n/d" . | wc -l); c3=$(grep -rni "canari" . | grep -vi "canary" | wc -l)
c4=$(grep -rn "—" . | grep -vE ":[0-9]+:\s*(//|/\*)" | wc -l)
c5=$(grep -rnE "(\\\$\{[a-z_.]*\.(id|task_id|worker_id|experiment_id)\}|[^a-z_.]\.id \|\| '—')" . | wc -l)
echo "(s)=$c1 n/d=$c2 canari=$c3 tiret_cadratin=$c4 id_brut=$c5"
