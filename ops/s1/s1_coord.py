#!/usr/bin/env python3
"""S1 (docs/PREREGISTRATION_S1.md) : bras A (it5) et B (teacher5) sur le MSI via le coordinateur, version deja approuvee ; bras OPEN et GUARD en local (ops/s1/run_local.sh).
Usage : s1_coord.py submit-ident | submit | status | ident | fetch    (statuts seulement : aucune issue affichee)"""
import sys, json, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "d2")); sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import d2bis_coord as D
from ofsi.rl2 import s1_verdict as V, d2bis_verdict as V2
MSI, PACK, EXP = D.MACHINES["msi"], 15, "s1_eval"; ROOT = D.MAIN; OUT = ROOT / "reports/s1/bruts"; IDT = ROOT / "reports/s1/identite"


def task(tid, arm, bots, seed0, n, prio=60):
    args = ["--agent", V.PLAN["agents"][arm], "--maps", "NorthAmerica", "--bots", str(bots), "--games", str(n), "--horizon", "2500", "--seed0", str(seed0), "--workers", "4", "--out", f"{tid}.json"]
    _safe = D.worker_safe(); assert all(_safe(x) for x in args)
    return {"id": tid, "kind": "script", "version": D.VERSION, "env": dict(D.ENV), "inputs": [dict(i) for i in D.IT4] if arm == "A" else [], "placement": {"workers": [MSI]}, "device_mode": "cpu",
            "params": {"script": "ofsi/rl2/eval_big.py", "args": args, "outputs": [f"{tid}.json"], "output_kind": "dataset"}, "req": {"cores": 4, "ram_gb": 6}, "est_cost": 120 * n, "unit": "seconds", "priority": prio, "value": 1}


def tasks():
    for k0 in range(0, V.PLAN["n"], PACK):
        for arm in "AB": yield task(f"s1_{arm}_p{k0 // PACK:02d}", arm, 20 if k0 < V.PLAN["games"] else 100, V.PLAN["seed0"] + k0, PACK)


def ident_tasks():
    for b, s0 in ((20, 99990000), (100, 99990002)):
        for arm in "AB": yield task(f"s1_ident{b}_{arm}", arm, b, s0, 2, 70)


def submit(ts):
    import subprocess, os
    p = pathlib.Path("/home/user/ofsi-worker/s1"); p.mkdir(exist_ok=True); f = p / f"{ts[0]['id']}.submit.json"
    f.write_text(json.dumps({"experiment": {"id": EXP, "title": "S1 criblage : it5 et teacher5, NorthAmerica Medium, bloc 85 M, 270 graines", "priority": 60}, "tasks": ts}))
    r = subprocess.run([sys.executable, str(D.RELEASE / "distributed/cli/ofsi_dist.py"), "submit", str(f)], env=dict(os.environ, OFSI_COORD_URL=D.COORD, OFSI_COORD_TOKEN=os.environ["OPEN_SI_ADMIN_TOKEN"]), capture_output=True, text=True)
    print(r.stdout[-600:], r.stderr[-600:]); return r.returncode


def rec(tid): d = D.api(f"/api/v1/tasks/{tid}"); return d, next((a["sha"] for a in ((d.get("result") or {}).get("artifacts") or []) if a["name"] == f"{tid}.json"), None)


def fetch(ts, dst):
    miss = 0
    for t in ts:
        d, sha = rec(t["id"])
        if d["status"] != "succeeded" or not sha: miss += 1; continue
        D.fetch(sha, dst / f"{t['id']}.json")
    print("absents :", miss); return miss


def main():
    c = sys.argv[1]
    if c == "submit-ident": return submit(list(ident_tasks()))
    if c == "submit": return submit(list(tasks()))
    if c == "status":
        n = {}
        for t in [*ident_tasks(), *tasks()]:
            try: s = rec(t["id"])[0]["status"]
            except Exception as e: s = f"absente ({getattr(e, 'code', type(e).__name__)})"
            n[s] = n.get(s, 0) + 1
        print(n); return 0
    if c == "fetch": return 3 if fetch(tasks(), OUT) else 0
    if c == "ident":
        if fetch(ident_tasks(), IDT): return 3
        ok = True
        for b in (20, 100):
            for arm in "AB":
                X, Y = json.load(open(IDT / f"s1_ident{b}_{arm}.json")), json.load(open(ROOT / f"reports/d2bis/identite/d2b_ident{b}_{arm}_local.json"))
                g = [{p["spec"]["_seed"]: [p.get(k) for k in V2.IDENT_KEYS] for p in Z["parties"]} for Z in (X, Y)]; same = g[0] == g[1] and len(g[0]) == 2 and X["agent"] == Y["agent"]
                print(b, arm, "IDENTIQUE" if same else "DIFFERENT"); ok &= same
        return 0 if ok else 8


if __name__ == "__main__": sys.exit(main())
