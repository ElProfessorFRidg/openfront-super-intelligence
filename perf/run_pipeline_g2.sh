#!/usr/bin/env bash
# Porte G2 (criblage EXPLORATOIRE) du pilote perception sv5 — docs/PREREGISTRATION_PERCEPTION_PILOTE.md §3, §6, §7 + addendum 2. REPRENABLE (eval_resume ; etape terminee sautee).
# 0. G0 : tests + empreintes des tetes (plan gele) + adaptateur du moteur == adapter/ ; 1. identite technique sur bg93900001-10 (bras A joue deux fois, issues NON interpretees) ;
# 2. bras C puis A sur bg93000001-270 ; 3. decision (ofsi/rl2/g2_decision.py, regles figees). Aucune analyse intermediaire.
# Lancer : nohup bash perf/run_pipeline_g2.sh 4 >> /tmp/g2_pipeline.log 2>&1 &
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
W="${1:-4}"; OUT=reports/perception_g2; mkdir -p "$OUT"; LOG="$OUT/pipeline.log"
export PATH="$ROOT/.venv/bin:$ROOT/tools/node24/node_modules/.bin:$PATH" PYTHONPATH=. OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share OFSI_SPAWNVIEW=v5 OFSI_DECODE_SEED=hash
C=$(python -c "import json;print(json.load(open('reports/plan_perception_pilote.json'))['bras']['C']['agent'])"); A=$(python -c "import json;print(json.load(open('reports/plan_perception_pilote.json'))['bras']['A']['agent'])")
echo "[$(date -Is)] G2 : C=$C A=$A workers $W" | tee -a "$LOG"
# ---- 0. G0 (code gele)
python - <<'EOF' | tee -a "$LOG"
import json, hashlib, pathlib
P = json.load(open("reports/plan_perception_pilote.json"))
for k in ("C", "A"):
    f = P["bras"][k]["agent"].split(":", 2)[2]; h = hashlib.sha256(open(f, "rb").read()).hexdigest()
    assert h == P["bras"][k]["sha256"], f"empreinte {k} {h} != plan"
assert hashlib.sha256(open(P["reseau_de_base_gele"]["ckpt"], "rb").read()).hexdigest() == P["reseau_de_base_gele"]["sha256"], "reseau de base"
for f in pathlib.Path("adapter").glob("*.mts"):
    assert (pathlib.Path("vendor/openfront-engine/osi") / f.name).read_bytes() == f.read_bytes(), f"adaptateur du moteur != adapter/ ({f.name})"
print("G0 empreintes : OK (tetes C/A, reseau de base, adaptateur synchronise)")
EOF
python ofsi/rl2/test_sv5_pilot.py 2>&1 | tail -1 | tee -a "$LOG"; python ofsi/rl2/test_spawn_view.py 2>&1 | tail -1 | tee -a "$LOG"; python ofsi/rl2/g2_decision.py --selftest | tee -a "$LOG"
[ -z "$(git status --porcelain --untracked-files=no -- ofsi adapter)" ] || { echo "ARRET : ofsi/ ou adapter/ modifies (git_dirty)" | tee -a "$LOG"; exit 3; }
done_json() { [ -f "$1" ] && python -c "import json,sys; json.load(open(sys.argv[1]))" "$1" 2>/dev/null; }
run() { nice -n 10 python ofsi/rl2/eval_big.py "$@" --horizon 2500 --workers "$W" 2>&1 | grep -v "Constructor total" | tee -a "$LOG"; }
# ---- 1. identite technique (bloc bg93900001-10 reserve a cet usage, issues non interpretees) : A joue deux fois les memes graines -> resultats identiques exiges
T="--maps NorthAmerica --bots 20 --games 10 --seed0 93900000"
done_json "$OUT/ident_a1.json" || run --agent "$A" $T --out "$OUT/ident_a1.json"
done_json "$OUT/ident_a2.json" || run --agent "$A" $T --out "$OUT/ident_a2.json"
python - <<'EOF' | tee -a "$LOG"
import json
K = ("end", "win", "survit", "tick", "steps", "tuiles_hist", "tuiles_finales", "rang", "part_territoire", "spawn")
a, b = ({p["spec"]["_seed"]: p for p in json.load(open(f"reports/perception_g2/ident_a{i}.json"))["parties"]} for i in (1, 2))
bad = [s for s in a if s not in b or any(a[s].get(k) != b[s].get(k) for k in K)]
print("identite technique (A x2, 10 graines) :", "OK" if not bad and len(a) == 10 else f"ECHEC {bad}")
assert not bad and len(a) == 10, "ECHEC identite technique : ARRET"
EOF
# ---- 2. criblage G2 (270 paires)
G="--maps NorthAmerica,Europe,World --bots 20,100 --games 45 --seed0 93000000"
done_json "$OUT/g2_C.json" || run --agent "$C" $G --out "$OUT/g2_C.json"
done_json "$OUT/g2_A.json" || run --agent "$A" $G --out "$OUT/g2_A.json"
# ---- 3. decision (regles figees ; REFUS si plan/identite non respectes)
python ofsi/rl2/g2_decision.py --c "$OUT/g2_C.json.partial.jsonl" --a "$OUT/g2_A.json.partial.jsonl" --out "$OUT/decision_g2.json" | tee -a "$LOG"
echo "[$(date -Is)] pipeline G2 termine" | tee -a "$LOG"
