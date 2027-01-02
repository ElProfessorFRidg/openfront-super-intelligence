#!/usr/bin/env bash
# OpenFront SI — tableau de bord des RESULTATS en un clic (Linux/macOS). Lecture seule, 127.0.0.1 uniquement, aucune dependance externe.
# Usage : ./ofsi_dashboard.sh [--port 8766] [--root CHEMIN] [--foreground] [--no-browser]
# Arret : ./ofsi_dashboard.sh --stop   (ou fermer le terminal en mode --foreground)
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; cd "$ROOT"
PORT=8766; DATA="$ROOT"; FG=0; BROWSER=1; STOP=0
while [ $# -gt 0 ]; do case "$1" in
  --port) PORT="$2"; shift 2;; --root) DATA="$2"; shift 2;; --foreground) FG=1; shift;; --no-browser) BROWSER=0; shift;; --stop) STOP=1; shift;;
  *) sed -n 2,4p "$0"; exit 2;; esac; done
case "$PORT" in ''|*[!0-9]*) echo "[ofsi] port invalide : $PORT"; exit 2;; esac
PY="$ROOT/.venv/bin/python"; [ -x "$PY" ] || PY="$(command -v python3 || command -v python)"
[ -n "$PY" ] || { echo "[ofsi] Python 3 introuvable"; exit 1; }
PIDF="$ROOT/.results_board.$PORT.pid"; URL="http://127.0.0.1:$PORT/"
if [ "$STOP" = 1 ]; then [ -f "$PIDF" ] && kill "$(cat "$PIDF")" 2>/dev/null && echo "[ofsi] tableau de bord arrete"; rm -f "$PIDF"; exit 0; fi
if [ "$FG" = 1 ]; then exec nice -n 19 "$PY" -m ofsi.results_board --port "$PORT" --root "$DATA"; fi
if [ -f "$PIDF" ] && kill -0 "$(cat "$PIDF")" 2>/dev/null; then echo "[ofsi] deja lance (PID $(cat "$PIDF"))"
else
  nohup nice -n 19 "$PY" -m ofsi.results_board --port "$PORT" --root "$DATA" > "$ROOT/results_board.log" 2>&1 &
  echo $! > "$PIDF"
  for _ in 1 2 3 4 5 6 7 8 9 10; do grep -q "http://127.0.0.1" "$ROOT/results_board.log" 2>/dev/null && break; sleep 0.5; done
  kill -0 "$(cat "$PIDF")" 2>/dev/null || { echo "[ofsi] ECHEC du demarrage :"; cat "$ROOT/results_board.log"; rm -f "$PIDF"; exit 1; }
fi
echo "[ofsi] resultats (lecture seule) : $URL   journal : results_board.log   arret : ./ofsi_dashboard.sh --stop"
if [ "$BROWSER" = 1 ]; then
  if command -v xdg-open >/dev/null; then xdg-open "$URL" >/dev/null 2>&1 &
  elif command -v open >/dev/null; then open "$URL"
  else echo "[ofsi] aucun navigateur detecte : ouvrir $URL"; fi
fi
