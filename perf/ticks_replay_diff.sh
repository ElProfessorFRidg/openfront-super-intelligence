#!/usr/bin/env bash
# Identite des surcharges OFSI_TICKS sur restauration de snapshot, reset Normal<->Compact et scenarios a bombes (adapter/scripts/ticks_replay.mts) :
# meme sequence jouee SANS (reference) puis AVEC OFSI_TICKS (defaut 1) ; sorties comparees ligne a ligne (hash moteur de chaque tick agrege, sha256 du
# snapshot complet tous les K ticks, recensement) + controle interne : rejeu apres restauration == premier passage.
# Usage : nice -n 19 bash perf/ticks_replay_diff.sh OUTDIR MAP BOTS T1 T2 K [options de ticks_replay.mts...]   (OFSI_TICKS_LANE=1 par defaut)
#         INJECT=border|attack|clusters|mirv : test NEGATIF (OFSI_TICKS_BREAK, divergence volontaire dans la voie rapide : le script DOIT echouer)
set -uo pipefail
cd "$(dirname "$0")/.."
OUT=${1:?OUT}; shift; mkdir -p "$OUT"; OUT=$(realpath "$OUT"); TAG=$(echo "$*" | tr ' =:' '___')
NODE=$PWD/tools/node24/node_modules/node/bin/node
diff -rq adapter vendor/openfront-engine/osi > /dev/null 2>&1 || { rm -rf vendor/openfront-engine/osi && cp -r adapter vendor/openfront-engine/osi; }   # resynchronise seulement si different
cd vendor/openfront-engine
env -u OFSI_TICKS "$NODE" --import tsx osi/scripts/ticks_replay.mts "$@" > "$OUT/$TAG.ref.jsonl" 2> "$OUT/$TAG.ref.err"
BRK=(); [ -n "${INJECT:-}" ] && BRK=(OFSI_TICKS_BREAK=$INJECT)
env "${BRK[@]}" OFSI_TICKS="${OFSI_TICKS_LANE:-1}" "$NODE" --import tsx osi/scripts/ticks_replay.mts "$@" > "$OUT/$TAG.fast.jsonl" 2> "$OUT/$TAG.fast.err"
cd ../..
/home/user/openfront-super-intelligence/.venv/bin/python - "$OUT/$TAG.ref.jsonl" "$OUT/$TAG.fast.jsonl" <<'EOF'
import json, sys
a = [json.loads(l) for l in open(sys.argv[1]) if l.startswith("{")]; b = [json.loads(l) for l in open(sys.argv[2]) if l.startswith("{")]
fa = [x for x in a if "fin" not in x]; fb = [x for x in b if "fin" not in x]
div = next((i for i, (x, y) in enumerate(zip(fa, fb)) if x != y), None)
if div is None and len(fa) != len(fb): div = min(len(fa), len(fb))
inner = []
for rows in (fa, fb):
    A = {x["tick"]: x["snap_sha"] for x in rows if x.get("label") == "A" and "snap_sha" in x}
    A2 = {x["tick"]: x["snap_sha"] for x in rows if x.get("label") == "A'" and "snap_sha" in x}
    inner.append(sum(1 for t in A2 if A.get(t) != A2[t]) if A2 else None)
ends = [x for x in fa if "end" in x]
print(json.dumps({"lines": len(fa), "identical": div is None and len(fa) > 0, "first_divergence": None if div is None else {"i": div, "ref": fa[div] if div < len(fa) else None, "fast": fb[div] if div < len(fb) else None},
                  "restore_replay_mismatch_ref_fast": inner, "restore_checkpoints": sum(1 for x in fa if x.get("label") == "A'" and "snap_sha" in x), "ends": ends,
                  "fast_stats": next((x for x in b if "fin" in x), None)}))
done_ = all(any("fin" in x for x in rows) for rows in (a, b))         # chaque voie doit etre allee jusqu'au bout (sinon voir .err)
if not done_: print(json.dumps({"ERREUR": "une voie ne s'est pas terminee (voir .err)"}))
sys.exit(0 if done_ and div is None and len(fa) > 0 and inner[1] in (0, None) and inner[0] in (0, None) else 1)
EOF
