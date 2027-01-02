# BC-spawn v2 (STR-048) : MEME recette que perf/run_bc_spawn.sh (agregat it2 + 3000 etats d'apparition v5, x5) MAIS :
#  - le x5 est un facteur d'ECHANTILLONNAGE d'entrainement (--oversample) : UN SEUL lien vers le shard d'apparition -> validation FIXE et NON dupliquee
#    (meme split par episode que l'ancienne recette : empreinte val_eps_sha256 dans pretrain_report.json) ; la val_bc n'est donc PAS comparable a celle de runs/bc_v5_spawn (gonflee x5).
#  - controle des ids d'episodes au chargement (collision entre shards distincts = arret) ; lignes collect_spawn detectees a issue INCONNUE (sans effet en BC pur).
#  - GROUP=1 : perte de GROUPE spawn (--spawn-group-loss : -log somme p des candidats de meme part de masse que l'etiquette) ; GROUP=0 (defaut) : perte standard.
# Ne modifie pas l'ancien script. Usage : GROUP=0|1 bash perf/run_bc_spawn_v2.sh   (OUT=... pour changer le dossier de sortie)
set -euo pipefail
export OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share
GROUP=${GROUP:-0}
AGG=data/agg_v5_it3v2
OUT=${OUT:-runs/bc_v5_spawn_v2_g${GROUP}}
rm -rf "$AGG"; mkdir -p "$AGG"
for f in data/agg_v5_it2/*.npz; do ln -s "$(readlink -f "$f")" "$AGG/$(basename "$f")"; done
ln -s "$(readlink -f data/spawn_v5/spawn_shard_0000.npz)" "$AGG/spawn_v5_shard_0000.npz"          # UN seul lien (plus de spawn_x1..x5)
EXTRA=()
if [ "$GROUP" = "1" ]; then EXTRA+=(--spawn-group-loss); fi
python ofsi/rl2/pretrain.py --method bc --data "$AGG/*.npz" --out "$OUT" --epochs 12 --loser-weight 1.0 --ema 0.999 --save-every-epoch --allow-unknown-provenance --patience 4 \
  --oversample "spawn_v5_*=5" ${EXTRA[@]+"${EXTRA[@]}"}
