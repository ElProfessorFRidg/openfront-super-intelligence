#!/usr/bin/env bash
# STR-081 — TEST DE FUMEE de la voie Z0 (docs/PROTOCOLE_OPENFRONT_ZERO.md §9). PAS une experience : quelques centaines de decisions, 1 moteur, aucune conclusion de force.
# Verifie : la voie PPO sans professeur tourne (init aleatoire, bc 0, kl 0, adversaires = bots/nations du moteur, curriculum --real), lignee Zero tracee et controlee,
# integrite de collecte (masques, MASKSTOP a l'apparition, logp/valeurs/avantages finis), debit et CPU ; temoin negatif : lancement contamine REFUSE ;
# evaluation courte (1 partie) : graine de decodage OFSI_DECODE_SEED=hash enregistree, apparition sans ordre parasite.
# Graines de DEVELOPPEMENT dediees (declarees au protocole) : graine d'entrainement 79000001 (graines moteur « s79000001u0-… »), partie d'evaluation bg79000101.
# Usage : perf/run_zero_smoke.sh OUT_DIR   (OUT_DIR hors de runs/ ; les checkpoints du smoke ne sont pas versionnes)
set -euo pipefail
cd "$(dirname "$0")/.."
OUT=${1:?dossier de sortie}; mkdir -p "$OUT"
PY=${PY:-.venv/bin/python}
export PATH=$PWD/tools/node24/node_modules/.bin:$PATH OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share
export TSX_TSCONFIG_PATH="$(readlink -f vendor/openfront-engine)/tsconfig.json" OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONPATH=$PWD
UPD=${UPD:-4}; T=${T:-64}
echo "== 1. PPO Z0 : $UPD mises a jour x $T pas x 1 env" | tee "$OUT/smoke.log"
nice -n 10 $PY ofsi/rl2/ppo2.py --name z0_smoke --run-root "$OUT" --lineage zero --init random --bc-coef 0 --kl-ref 0 --real --envs 1 --T "$T" \
  --updates "$UPD" --epochs 2 --mb 64 --seed 79000001 --max-steps 2500 --shape-gamma-match --ckpt-every 2 --device cpu >> "$OUT/smoke.log" 2>&1
echo "== 2. controle de lignee du checkpoint produit" | tee -a "$OUT/smoke.log"
$PY -m ofsi.rl2.lineage "$OUT/z0_smoke/ckpt_latest.pt" > "$OUT/lineage_check.json"
echo "== 3. temoin negatif : init professorale + imitation -> refus attendu" | tee -a "$OUT/smoke.log"
if $PY ofsi/rl2/ppo2.py --name z0_contamine --run-root "$OUT" --lineage zero --init runs/bc_v5_dagger3/ckpt_latest.pt --bc-coef 0.5 --bc-data "data/demos_v5/shard_*.npz" --envs 1 --device cpu >> "$OUT/smoke.log" 2>&1; then
  echo "ECHEC : le lancement contamine n'a PAS ete refuse" | tee -a "$OUT/smoke.log"; exit 1
else echo "refus confirme" | tee -a "$OUT/smoke.log"; fi
echo "== 4. evaluation courte (1 partie, horizon 30, bg79000101)" | tee -a "$OUT/smoke.log"
nice -n 10 $PY ofsi/rl2/eval_big.py --agent "$OUT/z0_smoke/ckpt_latest.pt" --maps Europe --bots 20 --games 1 --horizon 30 --seed0 79000100 --workers 1 \
  --trace-decisions 30 --out "$OUT/eval_smoke.json" >> "$OUT/smoke.log" 2>&1
echo "== 5. verdict technique (relecture des fichiers)" | tee -a "$OUT/smoke.log"
$PY perf/zero_smoke_summary.py "$OUT" | tee -a "$OUT/smoke.log"
echo "== fin" | tee -a "$OUT/smoke.log"
