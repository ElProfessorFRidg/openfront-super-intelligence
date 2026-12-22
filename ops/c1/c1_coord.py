#!/usr/bin/env python3
"""C1 (docs/PREREGISTRATION_C1.md) : OPEN contre teacher5, 72 paquets x 2 bras sur le MSI, version signee dee251fbeed4. Usage : c1_coord.py submit | status | fetch (statuts seulement : aucune issue affichee)"""
import sys, json, pathlib, collections
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "s1"))
import s1_coord as S
from ofsi.rl2 import c1_verdict as V
S.EXP = "c1_eval"; OUT = S.ROOT / "reports/c1/bruts"; PACK = 15


def tasks():
    for k0 in range(0, V.PLAN["n"], PACK):
        for arm, ag in V.PLAN["agents"].items(): yield S.task(f"c1_{arm}_p{k0 // PACK:02d}", ag, 20 if k0 < V.PLAN["games"] else 100, V.PLAN["seed0"] + k0, PACK)


def main():
    c = sys.argv[1]; ts = list(tasks()); assert len(ts) == 144 and S.VERSION == V.PLAN["version"]
    if c == "submit":
        import subprocess, os
        f = pathlib.Path("/home/user/ofsi-worker/s1/c1.submit.json"); f.write_text(json.dumps({"experiment": {"id": "c1_eval", "title": "C1 confirmation : OPEN contre v5, NorthAmerica Medium, bloc 86 M, 1 080 paires", "priority": 60}, "tasks": ts}))
        r = subprocess.run([sys.executable, str(S.D.RELEASE / "distributed/cli/ofsi_dist.py"), "submit", str(f)], env=dict(os.environ, OFSI_COORD_URL=S.D.COORD, OFSI_COORD_TOKEN=os.environ["OPEN_SI_ADMIN_TOKEN"]), capture_output=True, text=True)
        print(r.stdout[-600:], r.stderr[-600:]); return r.returncode
    if c == "status":
        n = collections.Counter()
        for t in ts:
            try: n[S.rec(t["id"])[0]["status"]] += 1
            except Exception as e: n[f"absente ({getattr(e, 'code', type(e).__name__)})"] += 1
        print(dict(n)); return 0
    if c == "fetch":
        OUT.mkdir(parents=True, exist_ok=True)
        if S.fetch(ts, OUT): return 3
        P = {}
        for t in ts: d = S.rec(t["id"])[0]; P[t["id"]] = {"version": d.get("version"), "inputs_sha256": [i.get("sha256") or i.get("sha") for i in d.get("inputs") or []], "worker": d.get("lease_worker"), "attempts": d.get("attempts") if not isinstance(d.get("attempts"), list) else len(d["attempts"])}
        (OUT.parent / "provenance.json").write_text(json.dumps(P, indent=1)); return 0


if __name__ == "__main__": sys.exit(main())
