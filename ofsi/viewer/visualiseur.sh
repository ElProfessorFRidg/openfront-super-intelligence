#!/usr/bin/env bash
# Visualiseur en direct OpenFront SI (Linux/macOS) : depuis la racine du depot.
cd "$(dirname "$0")/../.." || exit 1
[ -f .venv/bin/activate ] && . .venv/bin/activate
[ -d tools/node24/node_modules/.bin ] && export PATH="$PWD/tools/node24/node_modules/.bin:$PATH"
exec python -m ofsi.viewer.server "$@"
