#!/usr/bin/env bash
# STR-060 perf : verification d'IDENTITE puis mesure de DEBIT, voie de reference vs voie rapide (OFSI_FAST) [+ noyau natif Rust optionnel].
# A LANCER QUAND LES COEURS SONT LIBRES (aucun entrainement ni evaluation en cours) : sinon les chiffres sont faux et l'entrainement est ralenti.
# Usage : bash perf/bench_engine.sh [OUT_DIR]       (variables : HORIZON=300 GAMES=2 PAR=4 CASES=...)
# Sortie : OUT_DIR/{selftest,diff_ts,diff_native,diff_long,diff_reuse}.jsonl (identite), bench_<voie>.jsonl (debit 1 processus), scaling_<voie>.jsonl (debit N processus).
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT=$PWD
OUT=${1:-$ROOT/perf/out/bench_$(date +%Y%m%d_%H%M%S)}; mkdir -p "$OUT"
PY=${PY:-$ROOT/.venv/bin/python}; [ -x "$PY" ] || PY=/home/user/openfront-super-intelligence/.venv/bin/python
export OFSI_OBS=${OFSI_OBS:-v3} OFSI_FRACS=${OFSI_FRACS:-fine}
HORIZON=${HORIZON:-300}; GAMES=${GAMES:-2}; PAR=${PAR:-4}
CASES=${CASES:-"Europe:20,Iceland:100:compact,Britannia:100,Africa:20:compact,World:100,GiantWorldMap:100"}
echo "sortie : $OUT"; git rev-parse HEAD > "$OUT/git_head.txt"; nproc > "$OUT/nproc.txt"; uptime > "$OUT/uptime_avant.txt"

# 0) noyau natif (optionnel) : compilation sequentielle ; repli TS automatique s'il manque
NATIVE_OK=0
if command -v cargo >/dev/null 2>&1 || [ -x /root/.cargo/bin/cargo ]; then
  CARGO=$(command -v cargo || echo /root/.cargo/bin/cargo)
  (cd native/ofsi_kernels && "$CARGO" build --release -j1 && RUSTFLAGS="-C link-arg=-Wl,--unresolved-symbols=ignore-all" "$CARGO" test --release -j1) > "$OUT/native_build.log" 2>&1 \
    && cp native/ofsi_kernels/target/release/libofsi_kernels.so native/ofsi_kernels/ofsi_kernels.node && NATIVE_OK=1
fi
echo "natif : $NATIVE_OK"

# 1) IDENTITE (obligatoire avant toute mesure : si une voie diverge, ses chiffres de debit ne valent rien)
"$PY" perf/diff_engine.py --sync --cases "Europe:20" --horizon 12 --selftest | tee "$OUT/selftest.jsonl" || true
"$PY" perf/diff_engine.py --cases "$CASES" --horizon 60 | tee "$OUT/diff_ts.jsonl" || true
[ $NATIVE_OK = 1 ] && "$PY" perf/diff_engine.py --cases "$CASES" --horizon 60 --fast-env OFSI_NATIVE=1 | tee "$OUT/diff_native.jsonl" || true
"$PY" perf/diff_engine.py --cases "Europe:20,World:100,Iceland:100:compact" --horizon "$HORIZON" --seed lng | tee "$OUT/diff_long.jsonl" || true            # milieu de partie : grands territoires, constructions
"$PY" perf/diff_engine.py --cases "Iceland:100:compact,World:100" --horizon 40 --fast-reuse 2 --fast-warmup "Iceland:20,Iceland:20:compact,World:20:compact" | tee "$OUT/diff_reuse.jsonl" || true
"$PY" - "$OUT" <<'EOF'
import json, sys, pathlib
bad = []
for f in pathlib.Path(sys.argv[1]).glob("diff_*.jsonl"):
    for l in f.read_text().splitlines():
        d = json.loads(l)
        if "case" in d and not d.get("identical"): bad.append((f.name, d["case"], d.get("first_divergence") or d.get("error_ref")))
st = pathlib.Path(sys.argv[1], "selftest.jsonl").read_text()
if '"selftest": "OK"' not in st: bad.append(("selftest", "-", "injection non detectee"))
print("IDENTITE :", "OK" if not bad else bad)
sys.exit(1 if bad else 0)
EOF

# 2) DEBIT, un processus moteur a la fois (meme machine, memes parties) ; ordre des voies alterne pour limiter la derive thermique
LANES="ref fast refflag"; [ $NATIVE_OK = 1 ] && LANES="ref fast fastnative refflag"
for L in $LANES; do
  case $L in
    fastnative) "$PY" perf/bench_engine.py --lane fast --fast-env OFSI_NATIVE=1 --cases "$CASES" --horizon "$HORIZON" --games "$GAMES" | tee "$OUT/bench_fastnative.jsonl" ;;
    *)          "$PY" perf/bench_engine.py --lane "$L" --cases "$CASES" --horizon "$HORIZON" --games "$GAMES" | tee "$OUT/bench_$L.jsonl" ;;
  esac
done

# 3) DEBIT a N processus (charge realiste de l'entrainement : perf/scaling_probe.py, carte Onion, professeur v2)
REF_DIR=vendor/openfront-engine/osi_ref_$(git rev-parse --short "$(git merge-base HEAD main-vl3jm6)")   # exporte par diff_engine.py (adaptateur d origine)
OFSI_FAST= OFSI_DAEMON="$(basename "$REF_DIR")/daemon.mts" "$PY" perf/scaling_probe.py "1,$PAR" 60 | tee "$OUT/scaling_ref.jsonl"
OFSI_FAST=1 "$PY" perf/scaling_probe.py "1,$PAR" 60 | tee "$OUT/scaling_fast.jsonl"

# 4) resume
"$PY" - "$OUT" <<'EOF'
import json, sys, pathlib, collections
out = pathlib.Path(sys.argv[1]); rows = collections.defaultdict(dict)
for f in sorted(out.glob("bench_*.jsonl")):
    lane = f.stem[len("bench_"):]
    for l in f.read_text().splitlines():
        d = json.loads(l)
        if "summary" in d: rows[d["summary"]][lane] = d["dec_per_s_median"]
print(f"{'cas':28s} " + " ".join(f"{l:>11s}" for l in ("ref", "refflag", "fast", "fastnative")) + "   fast/ref")
for c, r in rows.items():
    print(f"{c:28s} " + " ".join(f"{r.get(l, float('nan')):11.2f}" for l in ("ref", "refflag", "fast", "fastnative")) + f"   {r.get('fast', 0) / max(1e-9, r.get('ref', 0)):.3f}")
EOF
uptime > "$OUT/uptime_apres.txt"
echo "termine : $OUT"
