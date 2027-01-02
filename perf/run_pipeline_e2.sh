#!/usr/bin/env bash
# Pipeline E2 (STR-088 §B) — docs/PREREGISTRATION_E2.md. REPRENABLE (chaque etape reprend son .partial.jsonl via eval_resume ; une etape terminee est sautee).
# NE PAS LANCER AUTOMATIQUEMENT. Prerequis verifies ici : evaluation H6 terminee (aucun eval_big sel90 en cours), tests E2 au vert, overlay de l'adaptateur a jour.
# Etapes : 0 tests + determinisme (rejeu instrumente d'une partie sel78 v5 via e2 mode none : doit reproduire le JSON) ; 1 temoin (v5 = TeacherV5E2 mode none) sur 360 + 60 (Asia) graines ;
#          2 bras hold (graines declenchees + 20 de controle) ; 3 bras sam (idem) ; 4 verdict (e2_verdict.py, plan fige) ; 5 (optionnel, pre-enregistre secondaire) bras cap.
# Usage : perf/run_pipeline_e2.sh [WORKERS=4]   (journal : reports/e2/pipeline.log)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
W="${1:-4}"; OUT=reports/e2; mkdir -p "$OUT"; LOG="$OUT/pipeline.log"
export PATH="$ROOT/.venv/bin:$ROOT/tools/node24/node_modules/.bin:$PATH" PYTHONPATH=. OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share
if pgrep -f "eval_big.py.*sel90" >/dev/null; then echo "H6 (eval_big sel90) encore en cours : E2 ne demarre pas (ressources + risque de fausser H6)." | tee -a "$LOG"; exit 2; fi
OV="${OFSI_E2_OVERLAY:-$HOME/.cache/ofsi_e2_overlay}"; export OFSI_DAEMON="$(perf/e2_overlay.sh "$OV" | sed 's/^OFSI_DAEMON=//')"
echo "[$(date -Is)] demon $OFSI_DAEMON adaptateur $(cat "$OV/ADAPTER_SHA256") ; workers $W" | tee -a "$LOG"
EXTRA=(); [ "$W" -gt 2 ] && EXTRA=(--allow-workers)
CTRL='e2:{"e2_mode": "none"}'; HOLD='e2:{"e2_mode": "hold", "trig_share": 0.25}'; SAM='e2:{"e2_mode": "sam", "trig_share": 0.25}'; CAP='e2:{"e2_mode": "cap", "trig_share": 0.25, "cap_pct": 63}'
run() { nice -n 10 python ofsi/rl2/e2_eval.py "$@" --workers "$W" "${EXTRA[@]}" 2>&1 | grep -v "Constructor total" | tee -a "$LOG"; }
done_json() { [ -f "$1" ] && python -c "import json,sys; json.load(open(sys.argv[1]))" "$1" 2>/dev/null; }

# ---- 0. tests rapides + controle de determinisme sur une partie DEJA consommee (sel78, retrospectif : aucune conclusion)
python ofsi/rl2/test_e2_events.py | tail -1 | tee -a "$LOG"; python ofsi/rl2/test_teacher_e2.py | tail -1 | tee -a "$LOG"; python ofsi/rl2/e2_verdict.py --selftest | tee -a "$LOG"
if ! done_json "$OUT/etape0_ok.json"; then
  run --agent "$CTRL" --replay benchmarks/sel78_v5_n270.json --seeds bg78000163 --out "$OUT/etape0_determinisme"
  python - <<'EOF' | tee -a "$LOG"
import json; r = [json.loads(l) for l in open("reports/e2/etape0_determinisme.jsonl")][-1]
# e2 mode none (agent different de celui du JSON : _reproduit_reference = None) est compare EXPLICITEMENT a v5 sur la meme graine
ref = {p["spec"]["_seed"]: p for p in json.load(open("benchmarks/sel78_v5_n270.json"))["parties"]}["bg78000163"]
K = ("end", "win", "survit", "tick", "steps", "tuiles_hist", "tuiles_finales", "rang", "part_territoire"); same = {k: r.get(k) == ref.get(k) for k in K}
print("etape 0 : e2 mode none == v5 (sel78 bg78000163) :", same)
assert all(same.values()), "ECHEC du controle de determinisme : ARRET"
json.dump({"ok": True, "champs": same}, open("reports/e2/etape0_ok.json", "w"))
EOF
fi
# ---- 1. temoin (toutes les graines du plan) + controle negatif Asia
done_json "$OUT/ctrl.json" || run --agent "$CTRL" --maps NorthAmerica,Europe --bots 20,100 --games 90 --seed0 92000000 --out "$OUT/ctrl.json"
done_json "$OUT/ctrl_asia.json" || run --agent "$CTRL" --maps Asia --bots 20,100 --games 30 --seed0 92001000 --out "$OUT/ctrl_asia.json"
# ---- 2/3. bras (graines declenchees dans le temoin + 20 graines non declenchees de controle de determinisme)
done_json "$OUT/hold.json" || run --agent "$HOLD" --maps NorthAmerica,Europe --bots 20,100 --games 90 --seed0 92000000 --seeds-from "$OUT/ctrl.json.partial.jsonl" --out "$OUT/hold.json"
done_json "$OUT/hold_asia.json" || run --agent "$HOLD" --maps Asia --bots 20,100 --games 30 --seed0 92001000 --seeds-from "$OUT/ctrl_asia.json.partial.jsonl" --out "$OUT/hold_asia.json"
done_json "$OUT/sam.json" || run --agent "$SAM" --maps NorthAmerica,Europe --bots 20,100 --games 90 --seed0 92000000 --seeds-from "$OUT/ctrl.json.partial.jsonl" --out "$OUT/sam.json"
# ---- 3b. amendement A2 (docs/PREREGISTRATION_E2.md) : graines restantes (non declenchees a 0,40 dans le temoin, hors check20) jouees dans chaque bras : aucune imputation
done_json "$OUT/hold_rest.json" || run --agent "$HOLD" --maps NorthAmerica,Europe --bots 20,100 --games 90 --seed0 92000000 --seeds-from "$OUT/ctrl.json.partial.jsonl" --select rest --out "$OUT/hold_rest.json"
done_json "$OUT/sam_rest.json" || run --agent "$SAM" --maps NorthAmerica,Europe --bots 20,100 --games 90 --seed0 92000000 --seeds-from "$OUT/ctrl.json.partial.jsonl" --select rest --out "$OUT/sam_rest.json"
# ---- 4. verdict (plan fige + A2 ; REFUS si determinisme/plan non respectes)
python ofsi/rl2/e2_verdict.py --ctrl "$OUT/ctrl.json.partial.jsonl" --hold "$OUT/hold.json.partial.jsonl,$OUT/hold_rest.json.partial.jsonl" --sam "$OUT/sam.json.partial.jsonl,$OUT/sam_rest.json.partial.jsonl" --out "$OUT/verdict.json" | tee -a "$LOG"
# ---- 5. (secondaire, seulement si le budget le permet ; deja pre-enregistre) : bras cap
if [ "${E2_CAP:-0}" = "1" ]; then
  done_json "$OUT/cap.json" || run --agent "$CAP" --maps NorthAmerica,Europe --bots 20,100 --games 90 --seed0 92000000 --seeds-from "$OUT/ctrl.json.partial.jsonl" --out "$OUT/cap.json"
  done_json "$OUT/cap_rest.json" || run --agent "$CAP" --maps NorthAmerica,Europe --bots 20,100 --games 90 --seed0 92000000 --seeds-from "$OUT/ctrl.json.partial.jsonl" --select rest --out "$OUT/cap_rest.json"
  python ofsi/rl2/e2_verdict.py --ctrl "$OUT/ctrl.json.partial.jsonl" --hold "$OUT/hold.json.partial.jsonl,$OUT/hold_rest.json.partial.jsonl" --sam "$OUT/sam.json.partial.jsonl,$OUT/sam_rest.json.partial.jsonl" --cap "$OUT/cap.json.partial.jsonl,$OUT/cap_rest.json.partial.jsonl" --out "$OUT/verdict_avec_cap.json" | tee -a "$LOG"
fi
echo "[$(date -Is)] pipeline E2 termine" | tee -a "$LOG"
