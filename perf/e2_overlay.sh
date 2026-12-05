#!/usr/bin/env bash
# E2 / STR-088 : prepare une COPIE de l'adaptateur (adapter/*.mts) dans un dossier HORS de vendor/ (liens symboliques vers le moteur vendored, en lecture seule),
# pour lancer le demon instrumente (osi/daemon_e2.mts) SANS toucher vendor/openfront-engine/osi (utilise par les evaluations en cours, ex. H6).
# Usage : perf/e2_overlay.sh [DOSSIER]   (defaut : $HOME/.cache/ofsi_e2_overlay) ; affiche la valeur a mettre dans OFSI_DAEMON.
# Le moteur (packages/, ressources, node_modules, tsconfig) reste celui de vendor/ : seule la couche adaptateur vient de adapter/ (empreinte SHA-256 affichee).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; V="$ROOT/vendor/openfront-engine"; D="${1:-$HOME/.cache/ofsi_e2_overlay}"
mkdir -p "$D/osi"
for f in node_modules packages tests resources tsconfig.json tsconfig.base.json package.json; do ln -sfn "$V/$f" "$D/$f"; done
rm -f "$D"/osi/*.mts; cp "$ROOT"/adapter/*.mts "$D/osi/"
SHA=$(cd "$D/osi" && for f in $(ls *.mts | sort); do printf '%s\0' "$f"; cat "$f"; printf '\0'; done | sha256sum | cut -d' ' -f1)
echo "$SHA" > "$D/ADAPTER_SHA256"
echo "OFSI_DAEMON=$D/osi/daemon_e2.mts"
