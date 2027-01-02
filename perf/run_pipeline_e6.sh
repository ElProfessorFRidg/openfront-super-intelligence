#!/usr/bin/env bash
# Pipeline E6 — ablation pre-enregistree de la rupture d'alliance dans `sam_pression` (docs/PREREGISTRATION_E6.md, plan ofsi/rl2/e6_verdict.py). REPRENABLE (eval_resume ; etape terminee sautee).
# A lancer depuis un worktree GELE (le depot principal reste libre pour d'autres developpements) avec un cache de surcouche PROPRE (~/.cache/ofsi_e6_overlay).
# 0. tests + selftest + git propre ; 1. identite technique (CHAQUE bras joue deux fois sur bg98900001-10, issues NON interpretees ni affichees) ;
# 2. temoin (complet) puis bras (sans rupture) sur bg98000001-1080 (NorthAmerica) ; 3. verdict unique (REFUS si un controle echoue). Aucune analyse intermediaire.
# Le journal n'affiche JAMAIS d'issue (e2_eval imprime seulement graine / ok / erreur ; contestation E5, objection 3).
# Lancer : nohup bash perf/run_pipeline_e6.sh 4 >> /tmp/e6_pipeline.log 2>&1 &
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
W="${1:-4}"; OUT=reports/e6; mkdir -p "$OUT"; LOG="$OUT/pipeline.log"
export PATH="$ROOT/.venv/bin:$ROOT/tools/node24/node_modules/.bin:$PATH" PYTHONPATH=. PYTHONUNBUFFERED=1 OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share
OV="${OFSI_E2_OVERLAY:-$HOME/.cache/ofsi_e6_overlay}"; export OFSI_DAEMON="$(perf/e2_overlay.sh "$OV" | sed 's/^OFSI_DAEMON=//')"
echo "[$(date -Is)] E6 : demon $OFSI_DAEMON adaptateur $(cat "$OV/ADAPTER_SHA256") ; workers $W ; HEAD $(git rev-parse HEAD)" | tee -a "$LOG"
EXTRA=(); [ "$W" -gt 2 ] && EXTRA=(--allow-workers)
CTRL='e2:{"e2_mode": "sam_pression", "trig_share": 0.25, "pression_seuil": 0.6, "pression_bateau": true, "pression_rupture": true}'
SANS='e2:{"e2_mode": "sam_pression", "trig_share": 0.25, "pression_seuil": 0.6, "pression_bateau": true, "pression_rupture": false}'
python - "$CTRL" "$SANS" <<'PY'
import sys; from ofsi.rl2.e6_verdict import PLAN
assert sys.argv[1] == PLAN["agents"]["ctrl"] and sys.argv[2] == PLAN["agents"]["sam"], "ECHEC : agents du pipeline != plan fige : ARRET"
PY
run() { nice -n 10 python ofsi/rl2/e2_eval.py "$@" --workers "$W" "${EXTRA[@]}" 2>&1 | grep -v "Constructor total" | tee -a "$LOG"; }
done_json() { [ -f "$1" ] && python -c "import json,sys; json.load(open(sys.argv[1]))" "$1" 2>/dev/null; }

# ---- 0. tests rapides + selftest + code propre
python ofsi/rl2/test_e2_events.py | tail -1 | tee -a "$LOG"; python ofsi/rl2/test_teacher_e2.py | tail -1 | tee -a "$LOG"
python ofsi/rl2/e6_verdict.py --selftest | tail -1 | tee -a "$LOG"; python ofsi/rl2/e6_verdict.py --plan | tail -1 | tee -a "$LOG"
if [ -n "$(git status --porcelain -- ofsi adapter)" ]; then echo "ECHEC : ofsi/ ou adapter/ modifies (git_dirty) : ARRET" | tee -a "$LOG"; exit 3; fi
# ---- 1. identite technique : chaque bras x2, 10 graines hors bloc principal
for B in complet sans_rupture; do
  AG="$CTRL"; [ "$B" = sans_rupture ] && AG="$SANS"
  for k in 1 2; do done_json "$OUT/ident_${B}_$k.json" || run --agent "$AG" --maps NorthAmerica --bots 20 --games 10 --seed0 98900000 --out "$ROOT/$OUT/ident_${B}_$k.json"; done
done
python - <<'PY' | tee -a "$LOG"
import json; from ofsi.rl2.e2_verdict import COMPARE
L = lambda p: {r["spec"]["_seed"]: r for r in map(json.loads, open(p)) if "error" not in r}
for B in ("complet", "sans_rupture"):
    a, b = L(f"reports/e6/ident_{B}_1.json.partial.jsonl"), L(f"reports/e6/ident_{B}_2.json.partial.jsonl")
    ok = len(a) == len(b) == 10 and set(a) == set(b) and all(a[s].get(k) == b[s].get(k) for s in a for k in COMPARE)
    print(f"identite technique ({B} x2, 10 graines) :", "OK" if ok else "ECHEC")
    assert ok, "ECHEC de l'identite technique : ARRET"
PY
# ---- 2. bras (toutes les graines du plan)
done_json "$OUT/complet.json" || run --agent "$CTRL" --maps NorthAmerica --bots 20,100 --games 540 --seed0 98000000 --out "$ROOT/$OUT/complet.json"
done_json "$OUT/sans_rupture.json" || run --agent "$SANS" --maps NorthAmerica --bots 20,100 --games 540 --seed0 98000000 --out "$ROOT/$OUT/sans_rupture.json"
# ---- 3. verdict unique
python ofsi/rl2/e6_verdict.py --ctrl "$OUT/complet.json.partial.jsonl" --sam "$OUT/sans_rupture.json.partial.jsonl" --out "$OUT/verdict.json" | tee -a "$LOG"
echo "[$(date -Is)] pipeline E6 termine" | tee -a "$LOG"
