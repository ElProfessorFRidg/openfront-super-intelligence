# taux "masse max" a l'apparition sur les 30 specs de selection (horizon 4) pour un checkpoint : perf/spawn_rate.sh CKPT NOM
A="--maps Europe,NorthAmerica,Asia --bots 20,100 --games 5 --horizon 4 --workers 2 --seed0 72000000"
python ofsi/rl2/eval_big.py --agent "$1" $A --out benchmarks/spawn_$2_n30.json >/dev/null 2>&1
python - "$2" <<'PY'
import json,sys,numpy as np
R=json.load(open(f"benchmarks/spawn_{sys.argv[1]}_n30.json"))["parties"]; ok=[r["spawn"] for r in R if r.get("spawn") and "masse" in r["spawn"]]
print(sys.argv[1],len(ok),"sur masse max:",np.mean([s["masse"]>=s["masse_max"]-1e-9 for s in ok]))
for m in ("Europe","NorthAmerica","Asia"):
    o=[r["spawn"] for r in R if r["spec"]["map"]==m and r.get("spawn") and "masse" in r["spawn"]]; print(" ",m,sum(s["masse"]>=s["masse_max"]-1e-9 for s in o),"/",len(o))
PY
