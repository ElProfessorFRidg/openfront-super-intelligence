#!/usr/bin/env bash
# Pipeline E4 — confirmation pre-enregistree de `sam` contre v5 (docs/PREREGISTRATION_E4.md, plan ofsi/rl2/e4_verdict.py). REPRENABLE (eval_resume ; etape terminee sautee).
# 0. tests + selftest du verdict + git propre ; 1. identite technique (temoin joue deux fois sur bg96900001-10, issues NON interpretees) ;
# 2. temoin puis sam sur bg96000001-1080 (toutes les graines, aucune imputation) ; 3. verdict unique (REFUS si un controle echoue). Aucune analyse intermediaire.
# Lancer : nohup bash perf/run_pipeline_e4.sh 4 >> /tmp/e4_pipeline.log 2>&1 &
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
W="${1:-4}"; OUT=reports/e4; mkdir -p "$OUT"; LOG="$OUT/pipeline.log"
export PATH="$ROOT/.venv/bin:$ROOT/tools/node24/node_modules/.bin:$PATH" PYTHONPATH=. OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share
OV="${OFSI_E2_OVERLAY:-$HOME/.cache/ofsi_e2_overlay}"; export OFSI_DAEMON="$(perf/e2_overlay.sh "$OV" | sed 's/^OFSI_DAEMON=//')"
echo "[$(date -Is)] E4 : demon $OFSI_DAEMON adaptateur $(cat "$OV/ADAPTER_SHA256") ; workers $W" | tee -a "$LOG"
EXTRA=(); [ "$W" -gt 2 ] && EXTRA=(--allow-workers)
CTRL='e2:{"e2_mode": "none", "trig_share": 0.25}'; SAM='e2:{"e2_mode": "sam", "trig_share": 0.25}'
python - "$CTRL" "$SAM" <<'EOF'
import sys; from ofsi.rl2.e4_verdict import PLAN
assert sys.argv[1] == PLAN["agents"]["ctrl"] and sys.argv[2] == PLAN["agents"]["sam"], "ECHEC : agents du pipeline != plan fige : ARRET"
EOF
run() { nice -n 10 python ofsi/rl2/e2_eval.py "$@" --workers "$W" "${EXTRA[@]}" 2>&1 | grep -v "Constructor total" | tee -a "$LOG"; }
done_json() { [ -f "$1" ] && python -c "import json,sys; json.load(open(sys.argv[1]))" "$1" 2>/dev/null; }

# ---- 0. tests rapides + selftest + code propre (git_dirty doit etre faux dans chaque partie)
python ofsi/rl2/test_e2_events.py | tail -1 | tee -a "$LOG"; python ofsi/rl2/test_teacher_e2.py | tail -1 | tee -a "$LOG"
python ofsi/rl2/e4_verdict.py --selftest | tail -1 | tee -a "$LOG"; python ofsi/rl2/e4_verdict.py --plan | tail -1 | tee -a "$LOG"
if [ -n "$(git status --porcelain -- ofsi adapter)" ]; then echo "ECHEC : ofsi/ ou adapter/ modifies (git_dirty) : ARRET" | tee -a "$LOG"; exit 3; fi
# ---- 1. identite technique (temoin x2, 10 graines hors bloc principal)
done_json "$OUT/ident_1.json" || run --agent "$CTRL" --maps NorthAmerica --bots 20 --games 10 --seed0 96900000 --out "$ROOT/$OUT/ident_1.json"
done_json "$OUT/ident_2.json" || run --agent "$CTRL" --maps NorthAmerica --bots 20 --games 10 --seed0 96900000 --out "$ROOT/$OUT/ident_2.json"
python - <<'EOF' | tee -a "$LOG"
import json; from ofsi.rl2.e2_verdict import COMPARE
L = lambda p: {r["spec"]["_seed"]: r for r in map(json.loads, open(p)) if "error" not in r}
a, b = L("reports/e4/ident_1.json.partial.jsonl"), L("reports/e4/ident_2.json.partial.jsonl")
ok = len(a) == len(b) == 10 and set(a) == set(b) and all(a[s].get(k) == b[s].get(k) for s in a for k in COMPARE)
print("identite technique (temoin x2, 10 graines) :", "OK" if ok else "ECHEC")
assert ok, "ECHEC de l'identite technique : ARRET"
EOF
# ---- 2. bras (toutes les graines du plan)
done_json "$OUT/ctrl.json" || run --agent "$CTRL" --maps NorthAmerica,Europe --bots 20,100 --games 270 --seed0 96000000 --out "$ROOT/$OUT/ctrl.json"
done_json "$OUT/sam.json" || run --agent "$SAM" --maps NorthAmerica,Europe --bots 20,100 --games 270 --seed0 96000000 --out "$ROOT/$OUT/sam.json"
# ---- 3. verdict unique
python ofsi/rl2/e4_verdict.py --ctrl "$OUT/ctrl.json.partial.jsonl" --sam "$OUT/sam.json.partial.jsonl" --out "$OUT/verdict.json" | tee -a "$LOG"
echo "[$(date -Is)] pipeline E4 termine" | tee -a "$LOG"
