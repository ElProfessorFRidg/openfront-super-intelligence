#!/usr/bin/env bash
# Exporte une COPIE du code du coordinateur (sans fusion, sans modifier la branche source) pour les tests de chaos locaux.
#   distributed_research/scripts/export_coordinator.sh [ref] [destination] [--patched]
# ref par defaut : origin/plan/worker-manager-v2 (34af532 au moment de l'audit ; contient 24ad3bc = « PR #2 » de STR-077).
# --patched applique distributed_research/patches/*.patch sur la copie (jamais sur la branche).
# Puis : OFSI_COORD_SRC=<destination> [OFSI_COORD_PATCHED=1] python -m pytest -q distributed_research/tests/
set -euo pipefail
REF="${1:-origin/plan/worker-manager-v2}"; DEST="${2:-$(mktemp -d)/coord}"; HERE="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$DEST"
git archive --format=tar "$REF" distributed docs/governance | tar -x -C "$DEST"
if [ "${3:-}" = "--patched" ]; then
  for p in "$HERE"/patches/*.patch; do (cd "$DEST" && patch -p1 --forward < "$p"); done
fi
echo "$DEST"
