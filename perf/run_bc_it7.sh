#!/bin/bash
# it7 = recette it6 A L'IDENTIQUE (run_bc_it6.sh), depuis zero ; seules les DONNEES changent : data/it7_reserve30 (271 taches dagger_it7, eleve it6 seul aux commandes, etiquettes ramenees au professeur a reserve 0,30). docs/PREREGISTRATION_I7.md
# Reprise a l'epoque pres : relancer le meme script. Refuse de demarrer si les donnees different du manifeste.
set -e; cd "$(dirname "$0")/.."; source .venv/bin/activate
export PYTHONPATH=. PYTHONUNBUFFERED=1 OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share
O=runs/bc_e2na_it7; LOG=reports/it7r/bc_it7.log; mkdir -p reports/it7r
python - <<'E'
import json, hashlib, pathlib, sys
M = json.load(open("reports/it7r/manifeste.json")); D = pathlib.Path("data/it7_reserve30"); F = {f.name for f in D.glob("*.npz")}
assert len({m["tache"] for m in M}) == 271 and F == {m["fichier"] for m in M} and len(F) == len(M), "fichiers et manifeste differents"
for m in M: assert hashlib.sha256((D / m["fichier"]).read_bytes()).hexdigest() == m["sha"], m["fichier"]
print("donnees conformes :", len(M), "fragments,", sum(m["decisions"] for m in M), "decisions")
E
echo "$(date -u +%FT%TZ) depart ; hote $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2) ; commit $(git rev-parse --short HEAD) ; reprise=$([ -f $O/resume.pt ] && echo oui || echo non)" >> $LOG
python ofsi/rl2/pretrain.py --method bc --data "data/it7_reserve30/*.npz" --out $O --epochs 24 --loser-weight 1.0 --ema 0.999 --save-every-epoch --allow-unknown-provenance --patience 4 --val-frac 0.05 --stream-rows 60000 --stream-groups 5 --resume >> $LOG 2>&1
cp $O/ckpt_latest.pt runs/_snap/spawn_it7_last.pt; sha256sum runs/_snap/spawn_it7_last.pt | cut -d" " -f1 > runs/_snap/spawn_it7_last.pt.sha256
python -c "from ofsi.rl2 import ckpt as C; C.load('runs/_snap/spawn_it7_last.pt', 'cpu'); print('smoke checkpoint it7 OK')" >> $LOG
echo "$(date -u +%FT%TZ) BC it7 TERMINE" >> $LOG
